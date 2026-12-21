#!/usr/bin/env python3
"""Build the WebEngage snapshot for the Sultan Engine dashboard and lock it so only the dashboard can read it.

Usage: python3 scripts/build_webengage.py RAW_DIR

RAW_DIR holds the WebEngage connector answers, saved unchanged, under these names:
  channels_ts.json      get_channel_overview_by_date CAMPAIGN_STATS_TIMESERIES, OVERALL, split CAMPAIGN_CHANNEL (daily)
  by_type.json          get_channel_overview_by_date CHANNEL_STATS_OVERVIEW, last 30 days, split CAMPAIGN_TYPE
  ev_activity.json      get_event_analytics day: A user_session_started UNIQUES, B user_session_started COUNT,
                        C app_installed COUNT, D app_uninstalled COUNT, E user_logged_in UNIQUES,
                        F goal_accomplish COUNT, G goal_accomplish UNIQUES
  ev_email.json         A email_accepted, B email_delivered, C email_open, D email_open UNIQUES, E email_click,
                        F email_bounce, G email_unsubscribe, H email_spam, I email_rejected (COUNT unless noted)
  ev_push.json          A gcm_notification_response, B push_notification_received, C push_notification_view,
                        D push_notification_click, E push_notification_failed, F push_notification_rejected,
                        G push_notification_close, H push_notification_click UNIQUES
  ev_inapp_wa_sms.json  A notification_view, B notification_click, C notification_close, D whatsapp_accepted,
                        E whatsapp_sent, F whatsapp_read, G whatsapp_click, H whatsapp_failed, I sms_accepted,
                        J sms_click, K sms_rejected
  mau.json              get_event_analytics month: A user_session_started UNIQUES, B goal_accomplish UNIQUES
  reach.json            get_reachability (account)
  users.json            get_user_count user_types all/known/unknown, sdks all/android/ios/web
  journeys.json         get_journey_stats status ACTIVE
  campaigns_*.json      search_campaigns_with_stats pages (any channel, any filter)

Missing files are skipped. The result is written to webengage.enc.json: the JSON is gzipped, encrypted with a
fresh AES-256-GCM key, and that key is encrypted with the dashboard's public key (keys/webengage_public.pem,
RSA-OAEP SHA-256). The private key never leaves the dashboard's server.
"""
import base64, datetime, glob, gzip, json, os, sys

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
raw = sys.argv[1]
SERIES = {
    'ev_activity': dict(A='dau', B='sessions', C='installs', D='uninstalls', E='logins', F='conversions', G='converters'),
    'ev_email': dict(A='em_sent', B='em_delivered', C='em_opens', D='em_openers', E='em_clicks', F='em_bounces', G='em_unsubs', H='em_spam', I='em_rejected'),
    'ev_push': dict(A='pn_sent', B='pn_received', C='pn_views', D='pn_clicks', E='pn_failed', F='pn_rejected', G='pn_dismissed', H='pn_clickers'),
    'ev_inapp_wa_sms': dict(A='ia_views', B='ia_clicks', C='ia_closes', D='wa_sent', E='wa_delivered', F='wa_read', G='wa_clicks', H='wa_failed', I='sms_sent', J='sms_clicks', K='sms_failed'),
}
CH = {'EMAIL': 'em', 'PUSH_NOTIFICATION': 'pn', 'IN_APP_NOTIFICATION': 'ia', 'WHATSAPP': 'wa', 'SMS': 'sms', 'ON_SITE_NOTIFICATION': 'os', 'WEB_PUSH': 'wp'}
CM = {'deliveries': 'c_del', 'opens': 'c_opens', 'clicks': 'c_clicks', 'users': 'c_users', 'revenue': 'c_rev', 'goal': 'c_goal',
      'unsubscribes': 'c_unsub', 'spam_reports': 'c_spam', 'click_conversions': 'c_clickconv', 'click_revenue': 'c_clickrev', 'campaigns': 'c_campaigns'}


def load(name):
    p = os.path.join(raw, name)
    if not os.path.exists(p):
        print('missing', name); return None
    d = json.load(open(p))
    return d.get('result', d) if isinstance(d, dict) else d


num = lambda v: 0 if v in (None, '') else (round(v, 4) if isinstance(v, float) else v)
daily = {}
day = lambda d: daily.setdefault(d, {'d': d})
for f, mp in SERIES.items():
    d = load(f + '.json')
    if not d: continue
    for dim in (d.get('data') or [{}])[0].get('dimensions', []):
        for s in dim.get('stats', []):
            if s.get('series') in mp: day(dim['value'][:10])[mp[s['series']]] = num(s.get('value'))
d = load('channels_ts.json')
if d:
    for ch in d.get('data', []):
        p = CH.get(ch.get('value'))
        if not p: continue
        for t in ch.get('timeseries', []):
            row = day(t['date'][:10])
            for k, v in (t.get('metrics') or {}).items():
                if k in CM: row[CM[k].replace('c_', p + '_c_')] = num(v)

mau = []
d = load('mau.json')
if d:
    for dim in (d.get('data') or [{}])[0].get('dimensions', []):
        st = {s['series']: s.get('value') for s in dim.get('stats', [])}
        mau.append({'month': dim['value'][:7], 'active': num(st.get('A')), 'converters': num(st.get('B'))})

by_type = []
d = load('by_type.json')
if d:
    for x in d.get('data', []):
        if x.get('value') != 'ALL': by_type.append({'type': x['value'].title(), **{k: num(v) for k, v in (x.get('metrics') or {}).items()}})

reach = load('reach.json') or {}
users = (load('users.json') or {}).get('users') or {}

journeys = []
d = load('journeys.json')
for j in (d or {}).get('journeys', []):
    s = j.get('stats') or {}
    journeys.append({'id': j.get('journey_id'), 'name': j.get('name', ''), 'status': j.get('status', ''), 'created': (j.get('created_on') or '')[:10],
                     'published': (j.get('first_published_on') or '')[:10], 'updated': (j.get('last_published_on') or '')[:10],
                     'entered': num(s.get('entered')), 'exited': num(s.get('exited')), 'steps': len(s.get('states') or []), 'tags': j.get('tags') or []})

camps = {}
for p in sorted(glob.glob(os.path.join(raw, 'campaigns_*.json'))):
    d = json.load(open(p)); d = d.get('result', d)
    for c in d.get('campaigns', []):
        s = c.get('stats') or {}
        camps[c['id']] = {'id': c['id'], 'name': c.get('name', ''), 'channel': c.get('channel', ''), 'status': c.get('send_status', ''), 'type': c.get('campaign_type', ''),
                          'created': (c.get('created_on') or '')[:10], 'start': (c.get('start_date') or '')[:16], 'tags': c.get('tags') or [],
                          'sent': num(s.get('sent')), 'delivered': num(s.get('delivered')), 'failed': num(s.get('failed')),
                          'opens': num(s.get('opens') or s.get('views') or s.get('reads')), 'unique_views': num(s.get('unique_views')), 'clicks': num(s.get('clicks')),
                          'conversions': num(s.get('conversion')), 'revenue': num(s.get('revenue')), 'click_conversions': num(s.get('click_through_conversion')),
                          'click_revenue': num(s.get('click_through_revenue')), 'delivery_rate': num(s.get('delivery_rate')),
                          'open_rate': num(s.get('open_rate') or s.get('read_rate')), 'ctr': num(s.get('click_through_rate')), 'conversion_rate': num(s.get('conversion_rate'))}

now = datetime.datetime.now(datetime.timezone.utc)
today_kw = (now + datetime.timedelta(hours=3)).date().isoformat()
for k in [k for k in daily if k >= today_kw]: del daily[k]  # today is still running: keep whole days only
snap = {'updated_at': now.strftime('%Y-%m-%dT%H:%M:%SZ'), 'currency': 'KWD', 'daily': [daily[k] for k in sorted(daily)], 'mau': mau, 'by_type': by_type,
        'reach': reach, 'users': users, 'journeys': journeys, 'campaigns': list(camps.values())}
days = snap['daily']
print(f"days {days[0]['d'] if days else '-'} to {days[-1]['d'] if days else '-'} ({len(days)}), campaigns {len(camps)}, journeys {len(journeys)}, total users {reach.get('total_users')}")

pub = serialization.load_pem_public_key(open(os.path.join(root, 'keys', 'webengage_public.pem'), 'rb').read())
key = AESGCM.generate_key(bit_length=256); iv = os.urandom(12)
body = AESGCM(key).encrypt(iv, gzip.compress(json.dumps(snap, ensure_ascii=False, separators=(',', ':')).encode()), None)
wrapped = pub.encrypt(key, padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
b64 = lambda b: base64.b64encode(b).decode()
out = {'v': 1, 'alg': 'RSA-OAEP-256 + A256GCM, gzip', 'updated_at': snap['updated_at'], 'key': b64(wrapped), 'iv': b64(iv), 'data': b64(body)}
json.dump(out, open(os.path.join(root, 'webengage.enc.json'), 'w'))
print('written webengage.enc.json,', len(out['data']) // 1024, 'KB')

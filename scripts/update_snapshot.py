#!/usr/bin/env python3
"""Merge fresh Meta Ad Library results into ads.json for the Sultan Engine Competitors tab.

Usage: python3 scripts/update_snapshot.py RAW_DIR
RAW_DIR holds one file per page, named <page_id>.json, each the JSON answer of the Ad Library search
(active ads reaching Kuwait, filtered by that page id): {"estimated_total_count": N, "ads": [...]}.
Pages are listed in pages.json. History keeps one reading per day (latest wins), up to 104 readings.
"""
import json, sys, os, datetime

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
raw_dir = sys.argv[1]
pages = json.load(open(os.path.join(root, 'pages.json')))
path = os.path.join(root, 'ads.json')
old = json.load(open(path)) if os.path.exists(path) else {"pages": []}
old_by = {str(p['page_id']): p for p in old.get('pages', [])}
now = datetime.datetime.now(datetime.timezone.utc)
today = (now + datetime.timedelta(hours=3)).date().isoformat()  # Kuwait date
out = []
for p in pages:
    pid = str(p['page_id']); f = os.path.join(raw_dir, pid + '.json')
    prev = old_by.get(pid, {})
    if not os.path.exists(f):
        print('missing', f, '- keeping previous data'); 
        if prev: out.append(prev)
        continue
    d = json.load(open(f))
    if isinstance(d, dict) and 'ads' not in d and 'data' in d: d = d['data']
    total = int(d.get('estimated_total_count') or len(d.get('ads', [])))
    ads = [{"id": str(a['id']), "title": a.get('ad_creative_link_title') or '', "created": a.get('ad_creation_time'),
            "start": a.get('ad_delivery_start_time'), "url": a.get('ad_snapshot_url') or f"https://www.facebook.com/ads/library/?id={a['id']}"}
           for a in d.get('ads', []) if str(a.get('page_id', pid)) == pid]
    hist = [h for h in prev.get('history', []) if h.get('date') != today] + [{"date": today, "active": total}]
    hist = sorted(hist, key=lambda h: h['date'])[-104:]
    out.append({"name": p['name'], "page_id": pid, "own": bool(p.get('own')), "active_total": total, "history": hist, "ads": ads})
    print(f"{p['name']}: {total} active, {len(ads)} sampled")
json.dump({"updated_at": now.strftime('%Y-%m-%dT%H:%M:%SZ'), "country": "KW", "pages": out}, open(path, 'w'), ensure_ascii=False, indent=1)

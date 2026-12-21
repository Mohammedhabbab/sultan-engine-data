// Reads the ads on a brand's Meta Ad Library page (pictures, text, format, call to action) and sends them to
// Sultan Engine. Run it in a browser tab that shows the brand's Ad Library page, for example:
//   https://www.facebook.com/ads/library/?active_status=active&ad_type=all&country=KW&search_type=page&view_all_page_id=<PAGE_ID>
// The page lists ads by how many people they reached, most first, so the order is kept as "rank".
// It then opens Sultan Engine with the results in the address (#cmp-sync=...). The dashboard, signed in as the
// owner, saves them and keeps a copy of each picture. Set SEND = false to only count what it finds.
(async () => {
  const SITE = 'https://sultan-engine.netlify.app'; const MAX = 40; const SEND = true;
  const pid = new URL(location.href).searchParams.get('view_all_page_id');
  if (!pid) return 'Open a brand Ad Library page first (its address has view_all_page_id).';
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const leaves = () => [...document.querySelectorAll('div,span')].filter((e) => e.childElementCount === 0 && /^Library ID:\s*\d+/.test(e.textContent.trim()));
  for (let i = 0, last = -1, still = 0; i < 30 && leaves().length < MAX; i++) {
    window.scrollBy(0, 1400); await sleep(800);
    const n = leaves().length; if (n === last) { if (++still >= 4) break; } else { still = 0; } last = n;
  }
  for (let y = document.documentElement.scrollHeight; y > 0; y -= 1200) { window.scrollTo(0, y); await sleep(160); }
  window.scrollTo(0, 0); await sleep(800);
  const fb = (u) => /^https:\/\/[^/]*fbcdn\.net\//.test(u || '');
  const creative = (i) => { const u = i.currentSrc || i.src; return fb(u) && !/\/t39\.30808-1\//.test(u) && !(i.naturalWidth && i.naturalWidth < 150); };
  const CTA = /^(shop now|learn more|order now|install now|install|see details|download|sign up|get offer|send message|send whatsapp message|book now|contact us|watch more|call now|apply now|subscribe|use app|get directions|see menu|buy now|get quote|open link|like page|follow|play game|listen now|get started|see more|view more)$/i;
  const items = []; const seen = new Set();
  for (const leaf of leaves()) {
    const id = (leaf.textContent.match(/(\d{6,})/) || [])[1]; if (!id || seen.has(id)) continue; seen.add(id);
    let card = leaf;
    while (card.parentElement && (card.parentElement.textContent.match(/Library ID:/g) || []).length === 1) card = card.parentElement;
    const text = card.innerText || '';
    const vid = card.querySelector('video');
    const srcs = [...new Set([...card.querySelectorAll('img')].filter(creative).map((i) => i.currentSrc || i.src))];
    const img = vid && fb(vid.poster) ? vid.poster : (srcs[0] || '');
    const bodyEl = card.querySelector('[style*="pre-wrap"]');
    let body = bodyEl ? bodyEl.innerText : (text.split(/\bSponsored\b/)[1] || '');
    body = body.replace(/\n{3,}/g, '\n\n').trim().slice(0, 500);
    const cta = ([...card.querySelectorAll('div,span')].find((e) => e.childElementCount === 0 && CTA.test(e.textContent.trim())) || {}).textContent || '';
    let domain = '';
    const out = [...card.querySelectorAll('a[href*="l.facebook.com/l.php"]')].map((a) => { try { return new URL(new URL(a.href).searchParams.get('u')).hostname; } catch (e) { return ''; } }).find(Boolean);
    if (out) domain = out.replace(/^www\./, '');
    else { const d = [...card.querySelectorAll('div,span')].find((e) => e.childElementCount === 0 && /^[A-Z0-9-]+(\.[A-Z0-9-]+)*\.[A-Z]{2,}$/.test(e.textContent.trim())); if (d) domain = d.textContent.trim().toLowerCase(); }
    items.push({id, img, format: vid ? 'Video' : (srcs.length > 1 ? 'Carousel' : 'Image'), body, cta: cta.trim(), domain,
      versions: /multiple versions/i.test(text) ? 2 : 0, copies: +((text.match(/(\d+)\s+ads?\s+use this creative/i) || [])[1] || 0),
      started: ((text.match(/Started running on ([^\n]+)/) || [])[1] || '').trim()});
    if (items.length >= MAX) break;
  }
  const summary = `${items.length} ads read, ${items.filter((x) => x.img).length} with pictures` + (SEND ? '. Opening Sultan Engine to save them.' : '.');
  if (SEND && items.length) setTimeout(() => { location.href = SITE + '/#cmp-sync=' + encodeURIComponent(JSON.stringify({page_id: pid, items})); }, 300);
  window.__seAds = items;
  return summary;
})();

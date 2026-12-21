# sultan-engine-data

Data that feeds the **Competitors** tab of Sultan Engine (https://sultan-engine.netlify.app).

- `ads.json`: weekly snapshot of active Meta ads reaching Kuwait for each page in `pages.json`
  (from the Meta Ad Library). The site reads it with a read-only token.
- `pages.json`: which Facebook pages are tracked. Add a competitor here (name + page id).
- `scripts/update_snapshot.py`: merges a fresh Ad Library pull into `ads.json` and keeps one reading per day.

Updated every Sunday by a scheduled Claude task.

## Ad pictures and text

The Ad Library API gives no pictures, so `scripts/extract_ads.js` reads them from each brand's public Ad Library page
in a browser (most-seen ads first, up to 40 per brand): picture, format, text, button, landing site, start date.
It then opens Sultan Engine with the results in the address; the dashboard, signed in as the owner, saves them and
keeps a copy of every picture (Facebook picture links expire within days). A weekly Claude task runs it in the
owner's browser for every page in `pages.json`.

## WebEngage snapshot

A daily Claude task reads WebEngage (users, reach, daily channel and event numbers, campaigns, journeys) and runs
`scripts/build_webengage.py RAW_DIR`, which writes `webengage.enc.json`. The file is encrypted with the dashboard's
public key (`keys/webengage_public.pem`, from https://sultan-engine.netlify.app/api/we-key); only the dashboard's
server holds the private key, so the numbers in this public repository cannot be read by anyone else.

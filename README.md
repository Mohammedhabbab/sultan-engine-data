# sultan-engine-data

Data that feeds the **Competitors** tab of Sultan Engine (https://sultan-engine.netlify.app).

- `ads.json`: weekly snapshot of active Meta ads reaching Kuwait for each page in `pages.json`
  (from the Meta Ad Library). The site reads it with a read-only token.
- `pages.json`: which Facebook pages are tracked. Add a competitor here (name + page id).
- `scripts/update_snapshot.py`: merges a fresh Ad Library pull into `ads.json` and keeps one reading per day.

Updated every Sunday by a scheduled Claude task.

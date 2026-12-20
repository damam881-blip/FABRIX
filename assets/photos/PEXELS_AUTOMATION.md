# Automated Pexels source recovery

This helper automates extraction of the real image URL from the actual Pexels page download control. It does not invent CDN URLs.

## Install (Windows PowerShell)

```powershell
py -m pip install playwright requests
py -m playwright install chromium
```

## Run from the FABRIX project root

Extract URLs from up to 10 unresolved Pexels pages first:

```powershell
py scripts\recover_pexels_downloads.py --limit 10 --headed
```

Process all unresolved Pexels pages and download review copies:

```powershell
py scripts\recover_pexels_downloads.py --download
```

Optional: run headless (default), adjust the polite delay, or limit a batch:

```powershell
py scripts\recover_pexels_downloads.py --limit 20 --download --delay 3
```

## Outputs and safety

- Updates only `assets/photos/recovered-photo-source-candidates.csv` with exact URLs observed from Pexels download actions.
- With `--download`, stores review copies in `assets/photos/photo-review/` and creates `index.html` for visual review.
- Failed pages are logged in `assets/photos/pexels-recovery-failures.txt`. Re-running skips rows that already have a direct URL.
- It does **not** edit `catalog-photo-sources.json`, product records, CSS, seed data, or the SQLite database.
- It does **not** approve a visual match or verify the license. Candidate rows remain `NEEDS_VISUAL_MATCH` / `NOT_VERIFIED`.
- Pexels may throttle or challenge automated browsing. If so, use `--headed` and complete any browser challenge manually, or retry later. Respect Pexels' site terms and download limits.

The script uses the page's own download control and captures the resulting `images.pexels.com` response. It never constructs a CDN URL from a photo ID.

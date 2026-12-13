# AGENTS.md

Flask homestay booking + shop app deployed on Vercel (auto-deploy from GitHub `main`).
See `SETUP_GUIDE.md` for current status, pending setup steps and user instructions.

## Commands
- Install: `pip install -r requirements.txt`
- Run: `python app.py` (http://127.0.0.1:5000)
- Test: `pytest`

## Architecture notes
- No database by design. Storage backend in `feaston/storage.py`:
  - `ExcelStorage`: `documents/<table>.xlsx` (local).
  - `GoogleSheetsStorage`: Google Sheet via Apps Script web app (`google_apps_script/Code.gs`),
    enabled by `GOOGLE_SCRIPT_URL` + `GOOGLE_SCRIPT_TOKEN`. Falls back to bundled Excel on read failure.
- Tables/columns defined in `TABLE_COLUMNS`: products, room_photos, bookings, shop_orders.
- Vercel filesystem is read-only: `FILES_WRITABLE` is false when `VERCEL` is set;
  `DATA_WRITABLE` (all saving, incl. image uploads) is true only locally or with Google Sheets configured.
- Images: `STORAGE.save_image()` writes to `documents/images/<folder>/` (Excel) or uploads to Google Drive
  `FeastOn Images/<folder>/` via the Apps Script `upload_image` action (Sheets). `image_path` is either relative to
  `documents/images/` (served by `/media/<path>`) or a full Drive URL; templates use the `image_url` filter.
- Upload limit 4 MB (`MAX_IMAGE_MB`, Vercel request body limit is 4.5 MB).
- Bookings contain Aadhaar/passport numbers: keep `documents/bookings.xlsx` and `shop_orders.xlsx` git-ignored.

## Verifying Vercel-like behaviour locally
Copy the repo to a temp dir, `chmod -R a-w` it, and run with `VERCEL=1 PYTHONDONTWRITEBYTECODE=1`.

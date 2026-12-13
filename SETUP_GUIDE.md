# FeastOn Setup Guide & Project Status

Live site: https://feaston-portal-stay.vercel.app/
GitHub: https://github.com/akhilgentoo/Feaston_portalStay (Vercel auto-deploys on push to `main`)

## Where things stand (last updated 2026-10-23)

Done:
- Fixed the Vercel `500 FUNCTION_INVOCATION_FAILED` crash (app tried to create folders on Vercel's read-only disk).
- All data moved from JSON to Excel files in `documents/`; images in `documents/images/`.
- Admin page has tabs: Stay Bookings, Shop Orders, Room Photos, Products, each with "Download Excel".
- Every booking emails full details to the admin and a confirmation to the guest.
- Google Sheets storage for the live site through Google Apps Script (no Google Cloud needed).
- Room photos and product (spice/handicraft) photos uploaded from the admin page are saved to Google Drive
  (`My Drive/FeastOn Images/rooms` and `/products`) and shown on the site from there.

Pending (in order):
1. Commits after `1dfd534` are **committed locally but not pushed** (booking emails, Google Sheets, Google Drive photos). Push with `git push origin main`.
2. Revoke the GitHub token that was pasted in chat (GitHub -> Settings -> Developer settings -> Personal access tokens).
3. Gmail app password + Vercel email settings (section A).
4. Google Sheet + Apps Script + Vercel settings (section B). Must be done on a computer browser or phone browser in "Desktop site" mode; the Sheets phone app has no Extensions menu.
5. Set `ADMIN_PASSWORD` and `FLASK_SECRET_KEY` in Vercel (admin login is `admin` / `admin123` until then).
6. Redeploy in Vercel after changing environment variables.

Never paste passwords, app passwords or secrets into chat; enter them directly in Vercel.

## How storage works

| Where the app runs | Bookings / orders / products saved to | Image uploads |
|---|---|---|
| Your Mac (`python app.py`) | Excel files in `documents/` | Saved to `documents/images/` |
| Vercel with Google settings | Google Sheet (tabs `products`, `room_photos`, `bookings`, `shop_orders`) | Google Drive folder `FeastOn Images/` (max 4 MB per photo) |
| Vercel without Google settings | Not saved (only emailed) | Blocked |

`documents/bookings.xlsx` and `documents/shop_orders.xlsx` are git-ignored because they contain Aadhaar/passport numbers.

## A. Gmail (sending booking/order emails)

1. Turn on 2-Step Verification: https://myaccount.google.com/security
2. Create an app password: https://myaccount.google.com/apppasswords (name it "FeastOn", copy the 16-character code).
3. Vercel -> Project -> Settings -> Environment Variables:

| Name | Value |
|---|---|
| `SMTP_HOST` | `smtp.gmail.com` |
| `SMTP_PORT` | `587` |
| `SMTP_USER` | your Gmail address |
| `SMTP_PASSWORD` | the 16-character app password (no spaces) |
| `SMTP_FROM` | your Gmail address |
| `ADMIN_EMAIL` | address that should receive bookings and orders |
| `ADMIN_PASSWORD` | a strong admin login password |
| `FLASK_SECRET_KEY` | any long random text |

## B. Google Sheets (saving data from the live site)

1. Go to https://sheets.google.com and create a blank sheet named **FeastOn Data**.
2. Open **Extensions -> Apps Script**.
   - On a phone: use Chrome/Safari (not the Sheets app) and switch on **Desktop site** (Chrome: menu -> Desktop site; Safari: aA -> Request Desktop Website).
3. Delete the existing code and paste all of `google_apps_script/Code.gs`.
   - On a phone: open the file on github.com, tap **Raw**, copy everything.
4. On line 4 replace `CHANGE_ME_TO_A_LONG_RANDOM_SECRET` with your own long random secret. Save.
5. **Deploy -> New deployment -> gear icon -> Web app**
   - Execute as: **Me**
   - Who has access: **Anyone** (safe: the script rejects requests without your secret)
6. Click Deploy -> Authorize access -> choose your Gmail. On "Google hasn't verified this app": **Advanced -> Go to (unsafe) -> Allow** (normal for your own script).
7. Copy the **Web app URL** (`https://script.google.com/macros/s/.../exec`).
8. Vercel -> Environment Variables:

| Name | Value |
|---|---|
| `GOOGLE_SCRIPT_URL` | the Web app URL |
| `GOOGLE_SCRIPT_TOKEN` | the same secret as line 4 of the script |

9. Redeploy in Vercel. The admin page should show **Data storage: Google Sheets**. Tabs are created automatically on first visit.

If you edit the script later: **Deploy -> Manage deployments -> Edit -> Version: New version** (keeps the same URL).
If you already deployed an older version of the script, paste the new `Code.gs`, deploy a **New version**, and accept the
extra Google Drive permission when asked.

## Adding room/product photos

On the live site (with section B done): log in to `/admin` -> **Room Photos** or **Products** tab -> upload.
Photos go to `My Drive/FeastOn Images/rooms` or `/products`, are shared as "anyone with the link can view",
and the link is saved in the Google Sheet. Max 4 MB per photo (Vercel upload limit).
Do not delete these Drive files, or the photo disappears from the site.

Locally (no Google settings): uploads are saved to `documents/images/rooms|products/`; commit and push to publish.

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py        # http://127.0.0.1:5000, admin at /admin
pytest               # run tests
```

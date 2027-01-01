"""Table storage backends: local Excel files (documents/*.xlsx) or a Google Sheet (one tab per table)."""

from __future__ import annotations

import base64
import json
import logging
import time
from pathlib import Path
from urllib import request as urlrequest

from feaston.excel_store import _to_cell, append_row, read_rows, write_rows

log = logging.getLogger(__name__)

TABLE_COLUMNS: dict[str, list[str]] = {
    "products": ["id", "name", "category", "unit_price", "unit_label", "description", "image_path"],
    "room_photos": ["id", "caption", "image_path", "uploaded_at_utc", "sort_order"],
    "bookings": [
        "submitted_at_utc", "checkin", "checkout", "days", "people", "group_type", "adults", "children", "infants",
        "resident_status", "primary_name", "second_name", "notification_method", "contact_email",
        "contact_mobile", "primary_aadhaar", "second_aadhaar", "primary_passport", "second_passport",
        "visa_details", "return_travel_details", "notification_status", "notification_detail",
        "booking_status",
    ],
    "shop_orders": [
        "submitted_at_utc", "customer_name", "customer_email", "customer_mobile", "customer_address",
        "fulfillment_type", "distance_km", "items", "subtotal", "delivery_charge", "total",
        "delivery_eta_text", "notifications", "order_status",
    ],
}


class ExcelStorage:
    label = "Excel files"

    def __init__(self, directory: Path):
        self.directory = directory

    def path(self, table: str) -> Path:
        return self.directory / f"{table}.xlsx"

    def exists(self, table: str) -> bool:
        return self.path(table).exists()

    def read_rows(self, table: str) -> list[dict]:
        return read_rows(self.path(table))

    def write_rows(self, table: str, rows: list[dict]) -> None:
        write_rows(self.path(table), TABLE_COLUMNS[table], rows, table)

    def append_row(self, table: str, row: dict) -> None:
        append_row(self.path(table), TABLE_COLUMNS[table], row, table)

    def update_cell(self, table: str, row_index: int, col: str, value: str) -> None:
        rows = read_rows(self.path(table))
        if 0 <= row_index < len(rows):
            rows[row_index][col] = value
            # Merge all known columns including any new ones
            all_cols = list(TABLE_COLUMNS[table])
            if col not in all_cols:
                all_cols.append(col)
            write_rows(self.path(table), all_cols, rows, table)

    def delete_row(self, table: str, col: str, value: str) -> None:
        rows = read_rows(self.path(table))
        remaining = [r for r in rows if str(r.get(col, "")) != str(value)]
        write_rows(self.path(table), TABLE_COLUMNS[table], remaining, table)

    def delete_file(self, file_id: str) -> None:  # noqa: ARG002
        pass  # Local files are referenced by relative path, nothing to delete here

    def save_image(self, folder: str, filename: str, mime_type: str, data: bytes) -> str:
        target = self.directory / "images" / folder / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return f"{folder}/{filename}"


def _http_post_json(url: str, payload: dict, timeout: float = 30) -> dict:
    req = urlrequest.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlrequest.urlopen(req, timeout=timeout) as response:  # noqa: S310 - fixed configured URL
        body = response.read().decode("utf-8", errors="replace")
    try:
        return json.loads(body)
    except ValueError:
        raise RuntimeError(
            "Google returned a web page instead of data. In Apps Script, check the deployment is a Web app "
            "with 'Execute as: Me' and 'Who has access: Anyone', and that GOOGLE_SCRIPT_URL ends with /exec."
        ) from None


class GoogleSheetsStorage:
    """Google Sheet accessed through an Apps Script web app (google_apps_script/Code.gs); no Google Cloud needed.

    Each table is a tab. Missing tabs are created and seeded from the bundled Excel files.
    Catalog reads (products, room photos) are cached briefly because each call takes ~1s.
    """

    label = "Google Sheets"
    CACHED_TABLES = {"products", "room_photos"}

    def __init__(self, script_url: str, token: str, seed: ExcelStorage, cache_seconds: float = 60, transport=None):
        self.script_url = script_url
        self.token = token
        self.seed = seed
        self.cache_seconds = cache_seconds
        self._transport = transport or _http_post_json
        self._cache: dict[str, tuple[float, list[dict]]] = {}

    def _call(self, action: str, table: str, **extra) -> dict:
        result = self._transport(self.script_url, {"token": self.token, "action": action, "table": table, **extra})
        if not result.get("ok"):
            raise RuntimeError(f"Google Sheets {action} {table} failed: {result.get('error', 'unknown error')}")
        return result

    def exists(self, table: str) -> bool:
        return True

    def check_connection(self) -> str | None:
        """Return None if the Apps Script answers correctly, otherwise a human-readable problem."""
        try:
            self._call("read", "bookings")
            return None
        except RuntimeError as exc:
            if "unauthorized" in str(exc):
                return (
                    "Google rejected the secret. GOOGLE_SCRIPT_TOKEN in Vercel must exactly match line 4 of the "
                    "Apps Script (without quotes), and after changing the script you must publish it via "
                    "Deploy -> Manage deployments -> Edit -> New version."
                )
            return str(exc)
        except Exception as exc:
            return f"Could not reach the Google Apps Script URL: {exc}"

    def read_rows(self, table: str) -> list[dict]:
        cached = self._cache.get(table)
        if cached and time.monotonic() - cached[0] < self.cache_seconds:
            return cached[1]
        try:
            result = self._call("read", table)
            rows = result.get("rows", [])
            if result.get("missing"):
                rows = self.seed.read_rows(table)
                self.write_rows(table, rows)
        except Exception:
            log.exception("Google Sheets read failed for %s; falling back to bundled Excel", table)
            return self.seed.read_rows(table)
        if table in self.CACHED_TABLES:
            self._cache[table] = (time.monotonic(), rows)
        return rows

    def write_rows(self, table: str, rows: list[dict]) -> None:
        headers = TABLE_COLUMNS[table]
        self._cache.pop(table, None)
        self._call("write", table, headers=headers, rows=[{h: _to_cell(r.get(h, "")) for h in headers} for r in rows])

    def append_row(self, table: str, row: dict) -> None:
        headers = TABLE_COLUMNS[table]
        self._cache.pop(table, None)
        self._call("append", table, headers=headers, row={h: _to_cell(row.get(h, "")) for h in headers})

    def update_cell(self, table: str, row_index: int, col: str, value: str) -> None:
        self._cache.pop(table, None)
        self._call("update_cell", table, row=row_index, col=col, value=value)

    def save_image(self, folder: str, filename: str, mime_type: str, data: bytes) -> str:
        """Upload to Google Drive (FeastOn Images/<folder>/) and return a public image URL."""
        result = self._transport(
            self.script_url,
            {
                "token": self.token,
                "action": "upload_image",
                "folder": folder,
                "filename": filename,
                "mime_type": mime_type,
                "data": base64.b64encode(data).decode("ascii"),
            },
        )
        if not result.get("ok"):
            raise RuntimeError(f"Google Drive upload failed: {result.get('error', 'unknown error')}")
        return result["url"]

    def delete_row(self, table: str, col: str, value: str) -> None:
        """Delete the sheet row where `col` == `value`, then invalidate cache."""
        self._cache.pop(table, None)
        self._call("delete_row", table, col=col, value=value)

    def delete_file(self, file_id: str) -> None:
        """Move a Google Drive file to trash by its file ID."""
        result = self._transport(
            self.script_url,
            {"token": self.token, "action": "delete_file", "file_id": file_id},
        )
        if not result.get("ok"):
            raise RuntimeError(f"Google Drive delete failed: {result.get('error', 'unknown error')}")

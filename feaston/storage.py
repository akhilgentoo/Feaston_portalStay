"""Table storage backends: local Excel files (documents/*.xlsx) or a Google Sheet (one tab per table)."""

from __future__ import annotations

import logging
from pathlib import Path

from feaston.excel_store import _to_cell, append_row, read_rows, write_rows

log = logging.getLogger(__name__)

TABLE_COLUMNS: dict[str, list[str]] = {
    "products": ["id", "name", "category", "unit_price", "unit_label", "description", "image_path"],
    "room_photos": ["id", "caption", "image_path", "uploaded_at_utc"],
    "bookings": [
        "submitted_at_utc", "days", "people", "group_type", "adults", "children", "infants",
        "resident_status", "primary_name", "second_name", "notification_method", "contact_email",
        "contact_mobile", "primary_aadhaar", "second_aadhaar", "primary_passport", "second_passport",
        "visa_details", "return_travel_details", "notification_status", "notification_detail",
    ],
    "shop_orders": [
        "submitted_at_utc", "customer_name", "customer_email", "customer_mobile", "fulfillment_type",
        "distance_km", "items", "subtotal", "delivery_charge", "total", "delivery_eta_text", "notifications",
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


class GoogleSheetsStorage:
    """Each table is a tab in one spreadsheet. Missing tabs are created and seeded from the bundled Excel files."""

    label = "Google Sheets"

    def __init__(self, sheet_id: str, credentials_info: dict, seed: ExcelStorage):
        self.sheet_id = sheet_id
        self.credentials_info = credentials_info
        self.seed = seed
        self._spreadsheet = None
        self._worksheets: dict = {}

    def _open(self):
        if self._spreadsheet is None:
            import gspread

            client = gspread.service_account_from_dict(self.credentials_info)
            self._spreadsheet = client.open_by_key(self.sheet_id)
        return self._spreadsheet

    def _worksheet(self, table: str):
        if table in self._worksheets:
            return self._worksheets[table]
        import gspread

        spreadsheet = self._open()
        try:
            worksheet = spreadsheet.worksheet(table)
        except gspread.WorksheetNotFound:
            headers = TABLE_COLUMNS[table]
            worksheet = spreadsheet.add_worksheet(title=table, rows=1000, cols=max(len(headers), 26))
            seed_rows = self.seed.read_rows(table)
            worksheet.update(
                values=[headers] + [[_to_cell(r.get(h, "")) for h in headers] for r in seed_rows],
                range_name="A1",
            )
        self._worksheets[table] = worksheet
        return worksheet

    def exists(self, table: str) -> bool:
        return True

    def read_rows(self, table: str) -> list[dict]:
        try:
            return self._worksheet(table).get_all_records(numericise_ignore=["all"], default_blank="")
        except Exception:
            log.exception("Google Sheets read failed for %s; falling back to bundled Excel", table)
            return self.seed.read_rows(table)

    def write_rows(self, table: str, rows: list[dict]) -> None:
        headers = TABLE_COLUMNS[table]
        worksheet = self._worksheet(table)
        worksheet.clear()
        worksheet.update(values=[headers] + [[_to_cell(r.get(h, "")) for h in headers] for r in rows], range_name="A1")

    def append_row(self, table: str, row: dict) -> None:
        worksheet = self._worksheet(table)
        headers = worksheet.row_values(1) or TABLE_COLUMNS[table]
        worksheet.append_row(
            [_to_cell(row.get(h, "")) for h in headers],
            insert_data_option="INSERT_ROWS",
            table_range="A1",
        )

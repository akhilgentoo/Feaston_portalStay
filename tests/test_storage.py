import gspread

from feaston.storage import TABLE_COLUMNS, ExcelStorage, GoogleSheetsStorage


class FakeWorksheet:
    def __init__(self):
        self.cells: list[list] = []

    def update(self, values, range_name=None):
        self.cells = [list(row) for row in values]

    def clear(self):
        self.cells = []

    def row_values(self, row):
        return self.cells[row - 1] if len(self.cells) >= row else []

    def append_row(self, values, insert_data_option=None, table_range=None):
        self.cells.append(list(values))

    def get_all_records(self, numericise_ignore=None, default_blank=""):
        headers, *rows = self.cells or [[]]
        return [{h: (str(v) if v != "" else default_blank) for h, v in zip(headers, row)} for row in rows]


class FakeSpreadsheet:
    def __init__(self):
        self.tabs: dict[str, FakeWorksheet] = {}

    def worksheet(self, title):
        if title not in self.tabs:
            raise gspread.WorksheetNotFound(title)
        return self.tabs[title]

    def add_worksheet(self, title, rows, cols):
        self.tabs[title] = FakeWorksheet()
        return self.tabs[title]


def _sheets(tmp_path):
    seed = ExcelStorage(tmp_path)
    seed.write_rows("products", [{"id": "p1", "name": "Pepper", "category": "Spices", "unit_price": 240}])
    storage = GoogleSheetsStorage("sheet-id", {}, seed=seed)
    storage._spreadsheet = FakeSpreadsheet()
    return storage


def test_missing_tab_is_created_and_seeded_from_excel(tmp_path):
    storage = _sheets(tmp_path)
    rows = storage.read_rows("products")
    assert rows[0]["name"] == "Pepper"
    assert storage._spreadsheet.tabs["products"].cells[0] == TABLE_COLUMNS["products"]


def test_append_keeps_id_numbers_as_text(tmp_path):
    storage = _sheets(tmp_path)
    storage.append_row("bookings", {"primary_name": "Ravi", "primary_aadhaar": "012345678901"})
    storage.append_row("bookings", {"primary_name": "Meera"})
    rows = storage.read_rows("bookings")
    assert [r["primary_name"] for r in rows] == ["Ravi", "Meera"]
    assert rows[0]["primary_aadhaar"] == "012345678901"


def test_write_rows_replaces_table(tmp_path):
    storage = _sheets(tmp_path)
    storage.write_rows("room_photos", [{"id": "r1", "caption": "Pool", "image_path": "rooms/a.webp"}])
    storage.write_rows("room_photos", [{"id": "r2", "caption": "Garden", "image_path": "rooms/b.webp"}])
    assert [r["id"] for r in storage.read_rows("room_photos")] == ["r2"]


def test_read_falls_back_to_excel_when_sheets_unavailable(tmp_path):
    storage = _sheets(tmp_path)

    def boom(_):
        raise RuntimeError("network down")

    storage._spreadsheet.worksheet = boom
    assert storage.read_rows("products")[0]["name"] == "Pepper"

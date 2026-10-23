from feaston.storage import TABLE_COLUMNS, ExcelStorage, GoogleSheetsStorage


class FakeAppsScript:
    """Mimics google_apps_script/Code.gs: tabs of text cells, header row first."""

    def __init__(self, token="secret"):
        self.token = token
        self.tabs: dict[str, list[list[str]]] = {}
        self.calls = 0

    def __call__(self, url, payload):
        self.calls += 1
        if payload["token"] != self.token:
            return {"ok": False, "error": "unauthorized"}
        table, action = payload["table"], payload["action"]
        if action == "read":
            if table not in self.tabs:
                return {"ok": True, "rows": [], "missing": True}
            headers, *rows = self.tabs[table]
            return {"ok": True, "rows": [dict(zip(headers, r)) for r in rows]}
        if action == "write":
            headers = payload["headers"]
            self.tabs[table] = [headers] + [[str(r.get(h, "")) for h in headers] for r in payload["rows"]]
            return {"ok": True}
        if action == "append":
            sheet = self.tabs.setdefault(table, [payload["headers"]])
            sheet.append([str(payload["row"].get(h, "")) for h in sheet[0]])
            return {"ok": True}
        return {"ok": False, "error": "unknown action"}


def _sheets(tmp_path, script=None, token="secret"):
    seed = ExcelStorage(tmp_path)
    seed.write_rows("products", [{"id": "p1", "name": "Pepper", "category": "Spices", "unit_price": 240}])
    script = script or FakeAppsScript()
    return GoogleSheetsStorage("https://script.example/exec", token, seed=seed, transport=script), script


def test_missing_tab_is_created_and_seeded_from_excel(tmp_path):
    storage, script = _sheets(tmp_path)
    assert storage.read_rows("products")[0]["name"] == "Pepper"
    assert script.tabs["products"][0] == TABLE_COLUMNS["products"]


def test_append_keeps_id_numbers_as_text(tmp_path):
    storage, _ = _sheets(tmp_path)
    storage.append_row("bookings", {"primary_name": "Ravi", "primary_aadhaar": "012345678901"})
    storage.append_row("bookings", {"primary_name": "Meera"})
    rows = storage.read_rows("bookings")
    assert [r["primary_name"] for r in rows] == ["Ravi", "Meera"]
    assert rows[0]["primary_aadhaar"] == "012345678901"


def test_write_rows_replaces_table_and_refreshes_cache(tmp_path):
    storage, _ = _sheets(tmp_path)
    storage.write_rows("room_photos", [{"id": "r1", "caption": "Pool", "image_path": "rooms/a.webp"}])
    assert [r["id"] for r in storage.read_rows("room_photos")] == ["r1"]
    storage.write_rows("room_photos", [{"id": "r2", "caption": "Garden", "image_path": "rooms/b.webp"}])
    assert [r["id"] for r in storage.read_rows("room_photos")] == ["r2"]


def test_catalog_reads_are_cached(tmp_path):
    storage, script = _sheets(tmp_path)
    storage.read_rows("products")
    calls = script.calls
    storage.read_rows("products")
    assert script.calls == calls


def test_wrong_token_falls_back_to_excel_for_reads(tmp_path):
    storage, _ = _sheets(tmp_path, token="wrong")
    assert storage.read_rows("products")[0]["name"] == "Pepper"


def test_read_falls_back_to_excel_when_network_fails(tmp_path):
    def down(url, payload):
        raise OSError("network down")

    storage, _ = _sheets(tmp_path, script=down)
    assert storage.read_rows("products")[0]["name"] == "Pepper"

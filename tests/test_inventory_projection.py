import json
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.request import ProxyHandler, build_opener

from app import connect, create_server

class InventoryProjectionTest(unittest.TestCase):
    def test_summary_matches_quality_of_inventory_without_changing_zero_or_missing_values(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "fixture.sqlite3"
            server = create_server(database)
            with connect(database) as db:
                db.execute("UPDATE assets SET value=?, observed_at=? WHERE id='P-01'", (float("inf"), "bad"))
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            client = build_opener(ProxyHandler({}))
            def get(path):
                with client.open(f"http://127.0.0.1:{server.server_port}" + path, timeout=3) as response:
                    return json.load(response)
            try:
                assets, summary = get("/api/assets")["items"], get("/api/summary")
                expected = {key: sum(row["quality"] == key for row in assets)
                            for key in ("valid", "stale", "missing", "invalid")}
                self.assertEqual(summary["quality_counts"], expected)
                self.assertEqual(summary["total"], len(assets))
                self.assertEqual(next(row["value"] for row in assets if row["id"] == "D-02"), 0)
                self.assertIsNone(next(row["value"] for row in assets if row["id"] == "D-03"))
                self.assertEqual(get("/api/assets?q=d-01")["items"][0]["id"], "D-01")
                first = get("/api/records?asset_id=P-02&limit=1&offset=0")
                second = get("/api/records?asset_id=P-02&limit=1&offset=1")
                self.assertEqual(first["total"], 5)
                self.assertNotEqual(first["items"][0]["id"], second["items"][0]["id"])
            finally:
                server.shutdown()
                server.server_close()
                thread.join()

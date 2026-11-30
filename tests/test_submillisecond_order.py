import csv
import io
import unittest
from test_asset_identifiers import serve, get
from app import connect


class SubmillisecondOrderTest(unittest.TestCase):
    def test_series_and_record_exports_order_exact_instants_across_offsets(self):
        earlier = "2026-11-20T08:00:00.000100+08:00"
        later = "2026-11-20T00:00:00.000200Z"
        with serve() as (db, base, client):
            with connect(db) as connection:
                connection.execute("DELETE FROM measurements WHERE asset_id='D-01'")
                connection.executemany("INSERT INTO measurements VALUES ('D-01',?,?)", [(later, 2.), (earlier, 1.)])
                connection.execute("DELETE FROM records WHERE asset_id='D-01'")
                connection.executemany("INSERT INTO records VALUES (?,'D-01',?,'检查','synthetic','ok','synthetic')", [("earlier", earlier), ("later", later)])
            self.assertEqual([x["value"] for x in get(client, base + "/api/assets/D-01/series")["items"]], [1., 2.])
            self.assertEqual([x["id"] for x in get(client, base + "/api/records?asset_id=D-01")["items"]], ["later", "earlier"])
            with client.open(base + "/api/records.csv?asset_id=D-01") as response:
                rows = list(csv.reader(io.StringIO(response.read().decode("utf-8-sig"))))
            self.assertEqual([row[0] for row in rows[1:]], ["later", "earlier"])

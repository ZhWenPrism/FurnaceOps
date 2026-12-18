from pathlib import Path
import tempfile
import unittest

from app import connect, initialize

class ChronologicalIndexTest(unittest.TestCase):
    def test_reinitialization_adds_query_indexes_without_changing_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.sqlite3"
            initialize(path)
            queries = [
                ("SELECT timestamp,value FROM measurements WHERE asset_id=? ORDER BY iso_utc(timestamp),timestamp", ["D-01"]),
                ("SELECT * FROM records ORDER BY iso_utc(timestamp) DESC,timestamp DESC,id LIMIT ? OFFSET ?", [2, 1]),
                ("SELECT * FROM records WHERE asset_id=? ORDER BY iso_utc(timestamp) DESC,timestamp DESC,id LIMIT ? OFFSET ?", ["D-01", 2, 1]),
            ]
            with connect(path) as db:
                before = [list(map(tuple, db.execute(sql, args))) for sql, args in queries]
                for row in db.execute("SELECT name FROM sqlite_master WHERE type='index' AND sql IS NOT NULL").fetchall():
                    db.execute('DROP INDEX "' + row[0].replace('"', '""') + '"')
            initialize(path)
            with connect(path) as db:
                after = [list(map(tuple, db.execute(sql, args))) for sql, args in queries]
                self.assertEqual(before, after)
                for sql, args in queries:
                    description = " ".join(str(row[3]) for row in db.execute("EXPLAIN QUERY PLAN " + sql, args))
                    self.assertNotIn("TEMP B-TREE", description.upper(), description)

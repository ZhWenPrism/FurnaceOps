from pathlib import Path
import sqlite3
import tempfile
import unittest

import asset_queries
from storage import connect, initialize


class RecordPageSnapshotTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "fixture.sqlite3"
        initialize(self.path)
        with connect(self.path) as db:
            db.execute("PRAGMA journal_mode=WAL").fetchone()

    def test_count_and_rows_stay_aligned_when_a_writer_commits_between_queries(self):
        path = self.path

        class AfterCount:
            def __init__(self, cursor):
                self.cursor = cursor

            def fetchone(self):
                value = self.cursor.fetchone()
                with connect(path) as writer:
                    writer.execute("INSERT INTO records SELECT 'R-concurrent',asset_id,timestamp,stage,title,result,note FROM records LIMIT 1")
                return value

        class Hook:
            def __init__(self, db):
                self.db = db

            def execute(self, sql, parameters=()):
                cursor = self.db.execute(sql, parameters)
                return AfterCount(cursor) if sql.startswith("SELECT COUNT(*)") else cursor

        with connect(self.path, readonly=True) as db:
            result = asset_queries.record_page(Hook(db), {}, "", [])
            self.assertEqual(result["total"], 30)
            self.assertEqual(len(result["items"]), 30)
            self.assertFalse(db.in_transaction)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM records").fetchone()[0], 31)

    def test_nested_read_does_not_commit_the_callers_transaction(self):
        with connect(self.path) as db:
            db.execute("BEGIN")
            asset_queries.record_page(db, {}, "", [])
            self.assertTrue(db.in_transaction)
            db.rollback()

    def test_failed_page_queries_release_their_snapshot(self):
        class BrokenPage:
            def __init__(self, db):
                self.db = db

            def execute(self, sql, parameters=()):
                if sql.startswith("SELECT *"):
                    raise sqlite3.OperationalError("synthetic read failure")
                return self.db.execute(sql, parameters)

        with connect(self.path, readonly=True) as db:
            with self.assertRaisesRegex(sqlite3.OperationalError, "synthetic read failure"):
                asset_queries.record_page(BrokenPage(db), {}, "", [])
            self.assertFalse(db.in_transaction)

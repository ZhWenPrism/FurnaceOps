from contextlib import contextmanager
import json
import unittest
from unittest.mock import patch
import test_app as support
from storage import connect


class RequestSnapshotTest(unittest.TestCase):
    setUpClass = classmethod(support.APITest.setUpClass.__func__)
    tearDownClass = classmethod(support.APITest.tearDownClass.__func__)
    raw = support.APITest.raw

    def test_asset_rows_and_provenance_use_the_same_read_snapshot(self):
        path = self.db
        with connect(path) as writer:
            writer.execute("PRAGMA journal_mode=WAL")
        published = []

        class Metadata:
            def __init__(self, cursor):
                self.cursor = cursor
            def fetchall(self):
                result = self.cursor.fetchall()
                if not published:
                    with connect(path) as writer:
                        writer.execute("UPDATE metadata SET value='concurrent source' WHERE key='source'")
                        writer.execute("UPDATE assets SET value=47.0 WHERE id='D-01'")
                    published.append(True)
                return result

        class Hook:
            def __init__(self, db):
                self.db = db
            def execute(self, sql, parameters=()):
                cursor = self.db.execute(sql, parameters)
                return Metadata(cursor) if sql.startswith('SELECT key,value') else cursor

        @contextmanager
        def reader(path, **options):
            with connect(path, **options) as db:
                yield Hook(db)

        with patch('app.connect', reader):
            status, body, _ = self.raw('/api/assets/D-01')
        self.assertEqual(status, 200)
        response = json.loads(body)
        self.assertEqual(response['asset']['value'], 32.4)
        self.assertNotEqual(response['source'], 'concurrent source')
        status, body, _ = self.raw('/api/assets/D-01')
        self.assertEqual(status, 200)
        response = json.loads(body)
        self.assertEqual(response['asset']['value'], 47.)
        self.assertEqual(response['source'], 'concurrent source')

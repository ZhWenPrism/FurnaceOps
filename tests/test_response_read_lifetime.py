import json
from contextlib import closing
import sqlite3
import unittest
from unittest.mock import patch
import app
import test_app as support


class ResponseReadLifetimeTest(unittest.TestCase):
    setUpClass = classmethod(support.APITest.setUpClass.__func__)
    tearDownClass = classmethod(support.APITest.tearDownClass.__func__)
    raw = support.APITest.raw

    def test_external_writers_can_commit_before_response_transmission(self):
        for path, method in (('/api/assets/D-01', 'send'), ('/api/records.csv', 'send_file')):
            failures = []
            original = getattr(app.Handler, method)
            database = self.db
            def send(handler, *args, **kwargs):
                try:
                    with closing(sqlite3.connect(database, timeout=.05)) as writer:
                        with writer:
                            writer.execute("UPDATE metadata SET value=value WHERE key='source'")
                except sqlite3.OperationalError as error:
                    failures.append(str(error))
                return original(handler, *args, **kwargs)
            with self.subTest(path=path), patch.object(app.Handler, method, send):
                status, body, _ = self.raw(path)
                self.assertEqual(status, 200)
                self.assertTrue(body)
                self.assertEqual(failures, [])

from contextlib import contextmanager
from http.client import HTTPConnection, IncompleteRead
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from app import create_server


class BrokenRead(io.BytesIO):
    def read(self, size=-1):
        if self.tell():
            raise OSError("synthetic private storage error")
        return super().read(3)


class CSVResponseFailureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.server = create_server(Path(cls.temp.name) / "fixture.sqlite3")
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        cls.temp.cleanup()

    def connection(self):
        client = HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        self.addCleanup(client.close)
        return client

    def test_late_export_failure_is_a_truncated_body_without_an_embedded_response(self):
        @contextmanager
        def export(*args):
            with BrokenRead(b"abcdefgh") as handle:
                yield handle

        with patch("app.record_csv", export):
            client = self.connection()
            client.request("GET", "/api/records.csv")
            response = client.getresponse()
            self.assertEqual(response.status, 200)
            with self.assertRaises(IncompleteRead) as raised:
                response.read()
            self.assertEqual(raised.exception.partial, b"abc")

    def test_failure_before_headers_retains_complete_json_errors_for_get_and_head(self):
        @contextmanager
        def export(*args):
            raise OSError("synthetic private storage error")
            yield

        for method in ("GET", "HEAD"):
            with self.subTest(method=method), patch("app.record_csv", export):
                client = self.connection()
                client.request(method, "/api/records.csv")
                response = client.getresponse()
                self.assertEqual(response.status, 500)
                body = response.read()
                if method == "HEAD":
                    self.assertEqual(body, b"")
                    self.assertGreater(int(response.getheader("Content-Length")), 0)
                else:
                    self.assertEqual(json.loads(body), {"error": "Internal server error"})

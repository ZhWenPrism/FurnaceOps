from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import ProxyHandler, build_opener

from app import Handler

class ReadOnlyDatabaseTest(unittest.TestCase):
    def test_failed_read_does_not_create_a_database(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.sqlite3"
            server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, database=path))
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                client = build_opener(ProxyHandler({}))
                with self.assertRaises(HTTPError) as caught:
                    client.open(f"http://127.0.0.1:{server.server_port}/api/assets", timeout=3)
                self.assertEqual(caught.exception.code, 500)
                caught.exception.close()
                self.assertFalse(path.exists(), "A read request created an empty database")
            finally:
                server.shutdown()
                server.server_close()
                thread.join()

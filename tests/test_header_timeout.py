import socket
import threading
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from http.client import HTTPConnection

import app


class HeaderTimeoutTests(unittest.TestCase):
    def test_stalled_headers_release_the_connection(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(app, "REQUEST_TIMEOUT", .1, create=True):
            server = app.create_server(Path(folder) / "test.sqlite3")
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                for prefix in (b"", b"GET /api/health HTTP/1.0\r\nX-Test: unfinished"):
                    with self.subTest(prefix=prefix), socket.create_connection(server.server_address, timeout=2) as client:
                        client.settimeout(1)
                        if prefix:
                            client.sendall(prefix)
                        self.assertEqual(client.recv(4096), b"")
                connection = HTTPConnection(*server.server_address, timeout=2)
                try:
                    connection.request("GET", "/api/health")
                    self.assertEqual(connection.getresponse().status, 200)
                finally:
                    connection.close()
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()

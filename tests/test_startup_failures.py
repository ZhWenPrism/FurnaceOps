from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

import app


class StartupFailures(unittest.TestCase):
    def test_occupied_port_does_not_create_a_database(self):
        with tempfile.TemporaryDirectory() as root, socket.socket() as occupied:
            occupied.bind(("127.0.0.1", 0))
            occupied.listen()
            database = Path(root) / "new" / "data.sqlite3"
            with self.assertRaises(OSError):
                app.create_server(database, occupied.getsockname()[1])
            self.assertFalse(database.parent.exists())

    def test_initialization_failure_releases_the_listener(self):
        servers = []
        real = app.ThreadingHTTPServer
        def construct(*args, **kwargs):
            server = real(*args, **kwargs)
            servers.append(server)
            return server
        with patch.object(app, "ThreadingHTTPServer", side_effect=construct), \
             patch.object(app, "initialize", side_effect=RuntimeError("fixture failure")):
            with self.assertRaisesRegex(RuntimeError, "fixture failure"):
                app.create_server("unused.sqlite3", 0)
        self.assertEqual(len(servers), 1)
        try:
            self.assertEqual(servers[0].fileno(), -1)
        finally:
            servers[0].server_close()


if __name__ == "__main__":
    unittest.main()

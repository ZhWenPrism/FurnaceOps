from pathlib import Path
import tempfile
import threading
import tracemalloc
import unittest
from urllib.request import ProxyHandler, build_opener

from app import connect, create_server

class CSVExportMemoryTest(unittest.TestCase):
    def test_large_export_is_complete_with_bounded_python_memory(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "fixture.sqlite3"
            server = create_server(database)
            with connect(database) as db:
                db.execute("DELETE FROM records")
                db.executemany("INSERT INTO records VALUES (?,?,?,?,?,?,?)",
                    ((f"L-{i:05d}", "D-01", "2026-10-11T10:00:00+08:00", "检查",
                      "item", "ok", "A" * 1024) for i in range(10000)))
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            client = build_opener(ProxyHandler({}))
            try:
                tracemalloc.start()
                received = lines = 0
                with client.open(f"http://127.0.0.1:{server.server_port}/api/records.csv", timeout=10) as response:
                    length = int(response.headers["Content-Length"])
                    first = True
                    while chunk := response.read(65536):
                        if first:
                            self.assertTrue(chunk.startswith(b"\xef\xbb\xbf"))
                            first = False
                        received += len(chunk)
                        lines += chunk.count(b"\n")
                _, peak = tracemalloc.get_traced_memory()
                self.assertEqual(received, length)
                self.assertEqual(lines, 10001)
                self.assertGreater(length, 10_000_000)
                self.assertLess(peak, 8 * 1024 * 1024)
            finally:
                tracemalloc.stop()
                server.shutdown()
                server.server_close()
                thread.join()

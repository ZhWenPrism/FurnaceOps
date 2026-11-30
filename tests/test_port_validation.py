from pathlib import Path
import tempfile
import unittest
from app import create_server


class PortValidationTest(unittest.TestCase):
    def test_invalid_ports_do_not_create_or_seed_a_database(self):
        for port in (-1, 65536, 1.5):
            with self.subTest(port=port), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "nested/demo.sqlite3"
                with self.assertRaises((ValueError, TypeError, OverflowError)):
                    create_server(path, port)
                self.assertFalse(path.exists())
                self.assertFalse(path.parent.exists())

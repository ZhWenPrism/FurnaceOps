import csv
import io
import unittest
from unittest.mock import patch

from csv_export import record_csv


class LegacySpool:
    def __init__(self, **kwargs):
        self.buffer = io.BytesIO()
    def __enter__(self):
        return self
    def __exit__(self, *args):
        self.buffer.close()
    def write(self, data):
        return self.buffer.write(data)
    def read(self, size=-1):
        return self.buffer.read(size)
    def seek(self, *args):
        return self.buffer.seek(*args)


class LegacyCSVSpoolTest(unittest.TestCase):
    def test_export_only_requires_the_python310_spool_protocol(self):
        row = dict(id="R-1", asset_id="D-01", timestamp="2026-10-11T10:00:00+08:00",
                   stage="检查", title='A "quoted" title', result="ok", note="first\nsecond")
        with patch("csv_export.tempfile.SpooledTemporaryFile", LegacySpool):
            with record_csv([row], "=source") as output:
                data = output.read()
        self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
        parsed = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[1], list(row.values()) + ["'=source"])
        self.assertTrue(output.buffer.closed)

"""Bounded-memory CSV export for asset records."""
from __future__ import annotations

from contextlib import contextmanager
import csv
import io
import tempfile


def safe_csv(value):
    text = str(value) if value is not None else ''
    if text.lstrip(' ').startswith(('\t','\r','\n')) or text.lstrip().startswith(('=','+','-','@')):
        return "'" + text
    return text


@contextmanager
def record_csv(rows, source):
    with tempfile.SpooledTemporaryFile(max_size=1024 * 1024, mode="w+b") as output:
        row_buffer = io.StringIO(newline="")
        writer = csv.writer(row_buffer)

        def write_row(values):
            row_buffer.seek(0)
            row_buffer.truncate(0)
            writer.writerow(values)
            output.write(row_buffer.getvalue().encode("utf-8"))

        output.write(b"\xef\xbb\xbf")
        write_row(['记录编号','构件编号','时间','阶段','事项','来源结果','备注','数据来源'])
        for row in rows:
            write_row([safe_csv(row[key]) for key in
                       ('id','asset_id','timestamp','stage','title','result','note')] + [safe_csv(source)])
        output.seek(0)
        yield output

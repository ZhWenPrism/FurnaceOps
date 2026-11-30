from contextlib import contextmanager
import json
from pathlib import Path
import tempfile
import threading
from urllib.error import HTTPError
from urllib.request import ProxyHandler, build_opener

from app import connect, create_server


@contextmanager
def serve():
    with tempfile.TemporaryDirectory() as directory:
        db = Path(directory) / "demo.sqlite3"
        server = create_server(db)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield db, "http://127.0.0.1:" + str(server.server_port), build_opener(ProxyHandler({}))
        finally:
            server.shutdown()
            server.server_close()
            worker.join()


def get(client, url):
    try:
        with client.open(url, timeout=3) as response:
            return json.load(response)
    except HTTPError as exc:
        raise AssertionError(f"Expected HTTP 200 for {url}, got {exc.code}") from exc

import unittest
from urllib.parse import quote


class AssetIdentifierTest(unittest.TestCase):
    def test_asset_ids_are_opaque_encoded_path_segments(self):
        with serve() as (db, base, client):
            for aid in ("组件 / ?#", "series"):
                with connect(db) as connection:
                    connection.execute("INSERT INTO assets SELECT ?,name,group_name,region,source_status,x,y,observed_at,value,unit FROM assets WHERE id='D-01'", (aid,))
                path = base + "/api/assets/" + quote(aid, safe="")
                self.assertEqual(get(client, path)["asset"]["id"], aid)
                self.assertEqual(get(client, path + "/series")["asset_id"], aid)

    def test_existing_ids_can_use_normal_percent_encoding(self):
        with serve() as (_, base, client):
            self.assertEqual(get(client, base + "/api/assets/%50-01")["asset"]["id"], "P-01")

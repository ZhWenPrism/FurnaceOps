"""Local, read-only asset-viewer prototype. Python 3.10+, no third-party packages."""
from __future__ import annotations

import argparse
from contextlib import ExitStack
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from numbers import Integral
from pathlib import Path
import sqlite3

from storage import connect, initialize
from api_routes import api_response
from http_transport import ResponseMixin, parse_target
from csv_export import record_csv, safe_csv
import asset_queries as queries
from asset_queries import BadRequest
from asset_domain import SNAPSHOT, SOURCE, STAGES, asset_payload, finite_observation, iso_utc, quality

REQUEST_TIMEOUT = 30
ROOT = Path(__file__).resolve().parent
STATIC = {'/': ('index.html', 'text/html'), '/app.js': ('app.js', 'text/javascript'),
          '/styles.css': ('styles.css', 'text/css')}


class Handler(ResponseMixin, BaseHTTPRequestHandler):
    server_version = 'AssetViewer/0.1'

    def __init__(self, *args, database, **kwargs):
        self.database = database
        super().__init__(*args, **kwargs)

    def setup(self):
        self.request.settimeout(REQUEST_TIMEOUT)
        super().setup()

    def log_message(self, *_):
        pass


    def do_POST(self):
        self.send({'error':'Read-only prototype: write operations are disabled.'},405,
                  extra={'Allow':'GET, HEAD'})

    do_PUT = do_POST
    do_DELETE = do_POST
    do_PATCH = do_POST

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        self._response_started = False
        try:
            parts, q = parse_target(self.path)
            if parts.path in STATIC:
                name, mime = STATIC[parts.path]
                self.send((ROOT/'static'/name).read_bytes(),content_type=mime)
                return
            with ExitStack() as resources:
                with connect(self.database, readonly=True) as db:
                    db.execute("BEGIN")
                    response = api_response(db, parts.path, q, resources, record_csv)
                if response.streamed:
                    self.send_file(response.data, response.content_type, response.extra)
                else:
                    self.send(response.data, response.status, response.content_type, response.extra)
        except (BadRequest,ValueError) as exc:
            self.error(str(exc))
        except Exception:
            # Do not expose database paths or stack traces in HTTP responses.
            self.error('Internal server error',500)


def create_server(path,port=0):
    if isinstance(port, bool) or not isinstance(port, Integral) or not 0 <= port <= 65535:
        raise ValueError('port must be an integer between 0 and 65535')
    server = ThreadingHTTPServer(('127.0.0.1',port),partial(Handler,database=Path(path)))
    try:
        initialize(path)
    except BaseException:
        server.server_close()
        raise
    return server


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=8767)
    parser.add_argument('--db',type=Path,default=ROOT/'runtime'/'demo.sqlite3')
    args = parser.parse_args()
    server = create_server(args.db,args.port)
    print(f'Asset viewer: http://127.0.0.1:{server.server_port}',flush=True)
    print('Synthetic data only. Read-only local prototype; not a production server.',flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


"""Local, read-only asset-viewer prototype. Python 3.10+, no third-party packages."""
from __future__ import annotations

import argparse
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from numbers import Integral
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import parse_qs, unquote, urlsplit

from storage import connect, initialize
from csv_export import record_csv, safe_csv
import asset_queries as queries
from asset_queries import BadRequest
from asset_domain import SNAPSHOT, SOURCE, STAGES, asset_payload, finite_observation, iso_utc, quality

REQUEST_TIMEOUT = 30
ROOT = Path(__file__).resolve().parent
STATIC = {'/': ('index.html', 'text/html'), '/app.js': ('app.js', 'text/javascript'),
          '/styles.css': ('styles.css', 'text/css')}


class Handler(BaseHTTPRequestHandler):
    server_version = 'AssetViewer/0.1'

    def __init__(self, *args, database, **kwargs):
        self.database = database
        super().__init__(*args, **kwargs)

    def setup(self):
        self.request.settimeout(REQUEST_TIMEOUT)
        super().setup()

    def log_message(self, *_):
        pass

    def send(self, data, status=200, content_type='application/json', extra=None):
        if isinstance(data, (dict,list)):
            data = json.dumps(data, ensure_ascii=False, allow_nan=False).encode('utf-8')
        elif isinstance(data,str):
            data = data.encode('utf-8')
        self._send_headers(len(data), status, content_type, extra)
        try:
            if self.command != 'HEAD':
                self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _send_headers(self, length, status=200, content_type="application/json", extra=None):
        self._response_started = True
        self.send_response(status)
        self.send_header('Content-Type', content_type+'; charset=utf-8')
        self.send_header('Content-Length', str(length))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'")
        for k,v in (extra or {}).items():
            self.send_header(k,v)
        self.end_headers()

    def send_file(self, handle, content_type, extra=None):
        length = handle.seek(0, 2)
        handle.seek(0)
        self._send_headers(length, content_type=content_type, extra=extra)
        if self.command == "HEAD":
            return
        try:
            while chunk := handle.read(65536):
                self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def error(self, message, status=400):
        if getattr(self, "_response_started", False):
            self.close_connection = True
            return
        self.send({'error':message}, status)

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
            parts = urlsplit(self.path)
            if len(parts.query)>2048:
                raise BadRequest('Query too long')
            q = parse_qs(parts.query, keep_blank_values=True, max_num_fields=10, errors='strict')
            for k,v in q.items():
                if len(v)!=1 or len(v[0])>128:
                    raise BadRequest('Invalid query parameter')
            q = {k:v[0] for k,v in q.items()}
            if parts.path in STATIC:
                name, mime = STATIC[parts.path]
                self.send((ROOT/'static'/name).read_bytes(),content_type=mime)
                return
            with connect(self.database, readonly=True) as db:
                db.execute("BEGIN")
                meta = dict(db.execute('SELECT key,value FROM metadata').fetchall())
                if parts.path == '/api/health':
                    self.send({'status':'ok','mode':'synthetic','version':'0.1.0'})
                elif parts.path == '/api/summary':
                    self.send(queries.summary(db, meta))
                elif parts.path == '/api/assets':
                    self.send({'items':queries.inventory(db, meta, q),'source':meta['source'],'snapshot':meta['snapshot']})
                elif (asset_route := re.fullmatch(r'/api/assets/([^/]+)(/series)?',parts.path)):
                    aid = unquote(asset_route.group(1), errors='strict')
                    a = queries.asset(db, aid, meta['snapshot'])
                    if a is None:
                        self.error('Asset not found',404)
                        return
                    if asset_route.group(2):
                        rows = queries.series(db, aid)
                        self.send({'asset_id':aid,'unit':a['unit'],'metric':a['metric'],'items':rows,'source':meta['source']})
                    else:
                        self.send({'asset':a,'source':meta['source'],'snapshot':meta['snapshot']})
                elif parts.path in ('/api/records','/api/records.csv'):
                    where, params = queries.record_selection(db, q)
                    sql = queries.record_sql(where)
                    if parts.path.endswith('.csv'):
                        with record_csv(db.execute(sql, params), meta['source']) as export:
                            self.send_file(export, content_type='text/csv', extra={'Content-Disposition':'attachment; filename="asset-records-demo.csv"'})
                    else:
                        self.send({**queries.record_page(db, q, where, params), 'source':meta['source']})
                else:
                    self.error('Not found',404)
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


"""Local, read-only asset-viewer prototype. Python 3.10+, no third-party packages."""
from __future__ import annotations

import argparse
import csv
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from numbers import Integral
import io
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import parse_qs, unquote, urlsplit

from storage import connect, initialize
from asset_domain import SNAPSHOT, SOURCE, STAGES, asset_payload, finite_observation, iso_utc, quality

REQUEST_TIMEOUT = 30
ROOT = Path(__file__).resolve().parent
STATIC = {'/': ('index.html', 'text/html'), '/app.js': ('app.js', 'text/javascript'),
          '/styles.css': ('styles.css', 'text/css')}


def safe_csv(value):
    text = str(value) if value is not None else ''
    if text.lstrip(' ').startswith(('\t','\r','\n')) or text.lstrip().startswith(('=','+','-','@')):
        return "'"+text
    return text


class BadRequest(Exception):
    pass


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
        self.send_response(status)
        self.send_header('Content-Type', content_type+'; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'")
        for k,v in (extra or {}).items():
            self.send_header(k,v)
        self.end_headers()
        try:
            if self.command != 'HEAD':
                self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def error(self, message, status=400):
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
                meta = dict(db.execute('SELECT key,value FROM metadata').fetchall())
                if parts.path in ('/api/summary','/api/assets'):
                    assets = [asset_payload(row, meta['snapshot']) for row in
                              db.execute('SELECT * FROM assets ORDER BY id')]
                if parts.path == '/api/health':
                    self.send({'status':'ok','mode':'synthetic','version':'0.1.0'})
                elif parts.path == '/api/summary':
                    counts = {s:sum(a['quality']==s for a in assets) for s in ('valid','stale','missing','invalid')}
                    self.send({'mode':'synthetic','source':meta['source'],'snapshot':meta['snapshot'],
                               'total':len(assets),'quality_counts':counts,
                               'records':db.execute('SELECT COUNT(*) FROM records').fetchone()[0]})
                elif parts.path == '/api/assets':
                    group = q.get('group','')
                    if group not in ('','吊盘','保护棚'):
                        raise BadRequest('Unknown group')
                    term = q.get('q','').casefold()
                    found = [a for a in assets if (not group or a['group_name']==group)
                             and (not term or term in (a['id']+' '+a['name']).casefold())]
                    self.send({'items':found,'source':meta['source'],'snapshot':meta['snapshot']})
                elif (asset_route := re.fullmatch(r'/api/assets/([^/]+)(/series)?',parts.path)):
                    aid = unquote(asset_route.group(1), errors='strict')
                    row = db.execute('SELECT * FROM assets WHERE id=?', (aid,)).fetchone()
                    if row is None:
                        self.error('Asset not found',404)
                        return
                    a = asset_payload(row, meta['snapshot'])
                    if asset_route.group(2):
                        rows = [dict(r) for r in db.execute('SELECT timestamp,value FROM measurements WHERE asset_id=? ORDER BY iso_utc(timestamp),timestamp',(aid,))]
                        for row in rows:
                            if not finite_observation(row['value']):
                                row['value'] = None
                        self.send({'asset_id':aid,'unit':a['unit'],'metric':a['metric'],'items':rows,'source':meta['source']})
                    else:
                        self.send({'asset':a,'source':meta['source'],'snapshot':meta['snapshot']})
                elif parts.path in ('/api/records','/api/records.csv'):
                    aid, stage = q.get('asset_id',''),q.get('stage','')
                    if aid and db.execute('SELECT 1 FROM assets WHERE id=?', (aid,)).fetchone() is None:
                        raise BadRequest('Unknown asset_id')
                    if stage and stage not in STAGES:
                        raise BadRequest('Unknown stage')
                    conditions, params = [],[]
                    for key,val in [('asset_id',aid),('stage',stage)]:
                        if val:
                            conditions.append(key+'=?')
                            params.append(val)
                    where = ' WHERE '+' AND '.join(conditions) if conditions else ''
                    sql = 'SELECT * FROM records'+where+' ORDER BY iso_utc(timestamp) DESC,timestamp DESC,id'
                    if parts.path.endswith('.csv'):
                        # Export the complete filtered result, independent of UI pagination.
                        rows = [dict(r) for r in db.execute(sql,params)]
                        out = io.StringIO(newline='')
                        writer = csv.writer(out)
                        writer.writerow(['记录编号','构件编号','时间','阶段','事项','来源结果','备注','数据来源'])
                        for row in rows:
                            writer.writerow([safe_csv(row[k]) for k in ('id','asset_id','timestamp','stage','title','result','note')]+[safe_csv(meta['source'])])
                        self.send('\ufeff'+out.getvalue(),content_type='text/csv',extra={'Content-Disposition':'attachment; filename="asset-records-demo.csv"'})
                    else:
                        limit,offset = int(q.get('limit',100)),int(q.get('offset',0))
                        if not 1<=limit<=200 or not 0<=offset<=100000:
                            raise BadRequest('Invalid pagination')
                        total = db.execute('SELECT COUNT(*) FROM records'+where,params).fetchone()[0]
                        rows = [dict(r) for r in db.execute(sql+' LIMIT ? OFFSET ?',params+[limit,offset])]
                        self.send({'items':rows,'total':total,'limit':limit,'offset':offset,'source':meta['source']})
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


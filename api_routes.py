"""Build API representations within a database snapshot."""
from __future__ import annotations

from dataclasses import dataclass
import re
from urllib.parse import unquote

import asset_queries as queries


@dataclass(frozen=True)
class APIResponse:
    data: object
    status: int = 200
    content_type: str = 'application/json'
    extra: dict | None = None
    streamed: bool = False


def api_response(db, path, query, resources, export_records):
    meta = dict(db.execute('SELECT key,value FROM metadata').fetchall())
    if path == '/api/health':
        return APIResponse({'status': 'ok', 'mode': 'synthetic', 'version': '0.1.0'})
    if path == '/api/summary':
        return APIResponse(queries.summary(db, meta))
    if path == '/api/assets':
        return APIResponse({'items': queries.inventory(db, meta, query), 'source': meta['source'], 'snapshot': meta['snapshot']})
    asset_route = re.fullmatch(r'/api/assets/([^/]+)(/series)?', path)
    if asset_route:
        aid = unquote(asset_route.group(1), errors='strict')
        asset = queries.asset(db, aid, meta['snapshot'])
        if asset is None:
            return APIResponse({'error': 'Asset not found'}, 404)
        if asset_route.group(2):
            return APIResponse({'asset_id': aid, 'unit': asset['unit'], 'metric': asset['metric'],
                                'items': queries.series(db, aid), 'source': meta['source']})
        return APIResponse({'asset': asset, 'source': meta['source'], 'snapshot': meta['snapshot']})
    if path in ('/api/records', '/api/records.csv'):
        where, params = queries.record_selection(db, query)
        if path.endswith('.csv'):
            handle = resources.enter_context(export_records(db.execute(queries.record_sql(where), params), meta['source']))
            return APIResponse(handle, content_type='text/csv',
                               extra={'Content-Disposition': 'attachment; filename="asset-records-demo.csv"'}, streamed=True)
        return APIResponse({**queries.record_page(db, query, where, params), 'source': meta['source']})
    return APIResponse({'error': 'Not found'}, 404)

"""HTTP framing and bounded request-target parsing."""
from __future__ import annotations

import json
from urllib.parse import parse_qs, urlsplit

from asset_queries import BadRequest


def parse_target(target):
    parts = urlsplit(target)
    if len(parts.query) > 2048:
        raise BadRequest('Query too long')
    query = parse_qs(parts.query, keep_blank_values=True, max_num_fields=10, errors='strict')
    for values in query.values():
        if len(values) != 1 or len(values[0]) > 128:
            raise BadRequest('Invalid query parameter')
    return parts, {key: values[0] for key, values in query.items()}


class ResponseMixin:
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

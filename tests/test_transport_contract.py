import json
import unittest
import test_app as support


class TransportContractTest(unittest.TestCase):
    setUpClass = classmethod(support.APITest.setUpClass.__func__)
    tearDownClass = classmethod(support.APITest.tearDownClass.__func__)
    raw = support.APITest.raw

    def test_head_headers_match_get_representations_for_api_csv_and_static_content(self):
        for path in ('/api/assets/D-01', '/api/records.csv?asset_id=D-01', '/app.js'):
            with self.subTest(path=path):
                status, body, get_headers = self.raw(path)
                head_status, head_body, head_headers = self.raw(path, 'HEAD')
                self.assertEqual((status, head_status), (200, 200))
                self.assertEqual(head_body, b'')
                self.assertEqual(int(head_headers['Content-Length']), len(body))
                for name in ('Content-Type', 'Cache-Control', 'Content-Security-Policy'):
                    self.assertEqual(get_headers[name], head_headers[name])

    def test_rejected_queries_keep_json_error_framing(self):
        status, body, headers = self.raw('/api/assets?q=a&q=b')
        self.assertEqual(status, 400)
        self.assertIn('error', json.loads(body))
        self.assertIn('application/json', headers['Content-Type'])

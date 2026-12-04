import unittest
import test_app as support


class QueryEncodingTest(unittest.TestCase):
    setUpClass = classmethod(support.APITest.setUpClass.__func__)
    tearDownClass = classmethod(support.APITest.tearDownClass.__func__)
    raw = support.APITest.raw
    data = support.APITest.data

    def test_invalid_utf8_names_and_values_return_a_bad_request(self):
        for path in ("/api/assets?q=%FF", "/api/records?asset_id=%C3%28",
                     "/api/health?%FF=value"):
            with self.subTest(path=path):
                self.assertEqual(self.raw(path)[0], 400)
                self.assertEqual(self.raw(path, "HEAD")[0], 400)

    def test_valid_unicode_filters_keep_their_existing_results(self):
        rows = self.data("/api/assets?group=%E5%90%8A%E7%9B%98")["items"]
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(row["group_name"] == "吊盘" for row in rows))

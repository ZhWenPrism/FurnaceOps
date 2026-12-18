import unittest
from app import asset_payload, iso_utc, quality

class AssetDomainTest(unittest.TestCase):
    def test_quality_boundaries_and_invalid_timestamps(self):
        at = "2026-10-11T02:00:00+00:00"
        for observed, expected in [
            ("2026-10-11T01:50:00Z", "valid"),
            ("2026-10-11T01:49:59.999999Z", "stale"),
            ("2026-10-11T02:00:00.000001Z", "invalid"),
            ("not-a-time", "invalid"),
            ("2026-10-11T02:00:00", "invalid"),
        ]:
            with self.subTest(observed=observed):
                self.assertEqual(quality(dict(value=0, observed_at=observed), at), expected)
        self.assertEqual(quality(dict(value=None, observed_at=at), at), "missing")
        self.assertEqual(quality(dict(value=float("inf"), observed_at=at), at), "invalid")

    def test_normalization_and_payload_do_not_mutate_input(self):
        self.assertEqual(iso_utc("2026-10-11T10:00:00.123456+08:00"), "2026-10-11T02:00:00.123456+00:00")
        self.assertEqual(iso_utc("2026-10-11T02:00:00"), "2026-10-11T02:00:00.000000+00:00")
        self.assertIsNone(iso_utc("bad"))
        row = dict(value=float("inf"), observed_at="2026-10-11T10:00:00+08:00")
        result = asset_payload(row, row["observed_at"])
        self.assertEqual(result["quality"], "invalid")
        self.assertIsNone(result["value"])
        self.assertEqual(row["value"], float("inf"))

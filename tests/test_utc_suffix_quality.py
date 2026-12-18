from datetime import datetime
import unittest
from unittest.mock import patch

import asset_domain


class LegacyDatetime:
    @staticmethod
    def fromisoformat(value):
        if isinstance(value, str) and value.endswith("Z"):
            raise ValueError("Python 3.10 does not accept Z")
        return datetime.fromisoformat(value)


class UTCSuffixQualityTest(unittest.TestCase):
    def test_z_suffix_is_normalized_without_accepting_naive_observations(self):
        with patch.object(asset_domain, "datetime", LegacyDatetime):
            for observed, expected in [
                ("2026-10-11T01:50:00Z", "valid"),
                ("2026-10-11T01:49:59.999999Z", "stale"),
                ("2026-10-11T02:00:00.000001Z", "invalid"),
                ("2026-10-11T02:00:00", "invalid"),
            ]:
                with self.subTest(observed=observed):
                    result = asset_domain.quality(dict(value=0, observed_at=observed), "2026-10-11T02:00:00+00:00")
                    self.assertEqual(result, expected)
            self.assertEqual(asset_domain.quality(dict(value=0, observed_at="2026-10-11T02:00:00Z"),
                                                  "2026-10-11T02:00:00Z"), "valid")

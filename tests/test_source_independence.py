import unittest
from lotto_lab.reconciliation import reconcile_observations

class TestSourceIndependence(unittest.TestCase):
    def test_same_independence_group_not_multi_source(self):
        # Two observations from same independence group
        obs = [
            {
                "game": "power_645", "draw_id": "1", "draw_date": "2026-01-01",
                "numbers": [1, 2, 3, 4, 5, 6], "bonus": [],
                "provider_id": "mirror_1", "independence_group": "group_vietvudanh"
            },
            {
                "game": "power_645", "draw_id": "1", "draw_date": "2026-01-01",
                "numbers": [1, 2, 3, 4, 5, 6], "bonus": [],
                "provider_id": "mirror_2", "independence_group": "group_vietvudanh"
            }
        ]
        res = reconcile_observations(obs)
        self.assertEqual(len(res["resolved"]), 1)
        # Should be SOURCE_INDEPENDENCE_UNKNOWN, NOT VERIFIED_MULTI_SOURCE
        self.assertEqual(res["resolved"][0]["status"], "SOURCE_INDEPENDENCE_UNKNOWN")

    def test_unknown_provenance_not_multi_source(self):
        # One known, one unknown
        obs = [
            {
                "game": "power_645", "draw_id": "1", "draw_date": "2026-01-01",
                "numbers": [1, 2, 3, 4, 5, 6], "bonus": [],
                "provider_id": "mirror", "independence_group": "group_vietvudanh"
            },
            {
                "game": "power_645", "draw_id": "1", "draw_date": "2026-01-01",
                "numbers": [1, 2, 3, 4, 5, 6], "bonus": [],
                "provider_id": "local_file", "independence_group": "unknown"
            }
        ]
        res = reconcile_observations(obs)
        self.assertEqual(len(res["resolved"]), 1)
        self.assertEqual(res["resolved"][0]["status"], "SOURCE_INDEPENDENCE_UNKNOWN")

    def test_distinct_independent_groups_verified(self):
        # Two truly independent sources
        obs = [
            {
                "game": "power_645", "draw_id": "1", "draw_date": "2026-01-01",
                "numbers": [1, 2, 3, 4, 5, 6], "bonus": [],
                "provider_id": "mirror", "independence_group": "group_vietvudanh"
            },
            {
                "game": "power_645", "draw_id": "1", "draw_date": "2026-01-01",
                "numbers": [1, 2, 3, 4, 5, 6], "bonus": [],
                "provider_id": "official", "independence_group": "group_vietlott_official"
            }
        ]
        res = reconcile_observations(obs)
        self.assertEqual(len(res["resolved"]), 1)
        self.assertEqual(res["resolved"][0]["status"], "VERIFIED_MULTI_SOURCE")

if __name__ == '__main__':
    unittest.main()

import unittest
from lotto_lab.reconciliation import reconcile_observations

class TestIntegrity(unittest.TestCase):
    def test_reconciliation_multi_source(self):
        obs = [
            {"game": "g1", "draw_id": "1", "draw_date": "2026-01-01", "numbers": [1,2,3], "bonus": [], "provider_id": "p1", "independence_group": "group_a"},
            {"game": "g1", "draw_id": "1", "draw_date": "2026-01-01", "numbers": [1,2,3], "bonus": [], "provider_id": "p2", "independence_group": "group_b"}
        ]
        res = reconcile_observations(obs)
        self.assertEqual(len(res["resolved"]), 1)
        self.assertEqual(res["resolved"][0]["status"], "VERIFIED_MULTI_SOURCE")
        self.assertEqual(len(res["conflicts"]), 0)
        
    def test_reconciliation_conflict(self):
        obs = [
            {"game": "g1", "draw_id": "1", "draw_date": "2026-01-01", "numbers": [1,2,3], "bonus": [], "provider_id": "p1"},
            {"game": "g1", "draw_id": "1", "draw_date": "2026-01-01", "numbers": [1,2,4], "bonus": [], "provider_id": "p2"}
        ]
        res = reconcile_observations(obs)
        self.assertEqual(len(res["resolved"]), 0)
        self.assertEqual(len(res["conflicts"]), 1)

if __name__ == '__main__':
    unittest.main()

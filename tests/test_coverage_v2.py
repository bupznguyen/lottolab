import unittest
from lotto_lab.engine import coverage_tickets_v2

class TestCoverageV2(unittest.TestCase):
    def test_coverage_optimizer(self):
        res = coverage_tickets_v2("power_645", 5, pool_size=100, strength="fast")
        self.assertEqual(len(res["tickets"]), 5)
        for t in res["tickets"]:
            self.assertEqual(len(t), 6)
            self.assertEqual(len(set(t)), 6)
            self.assertTrue(all(1 <= n <= 45 for n in t))
            
        # Ensure no duplicate tickets
        t_tuples = [tuple(t) for t in res["tickets"]]
        self.assertEqual(len(set(t_tuples)), len(t_tuples))

if __name__ == '__main__':
    unittest.main()

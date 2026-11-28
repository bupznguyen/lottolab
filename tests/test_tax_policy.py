import unittest
from lotto_lab.tax_policy import (
    calculate_lottery_tax,
    get_tax_policy,
    VI_LOTTERY_FROM_2026_07_01,
    VI_LOTTERY_PRE_2026_07_01
)

class TestTaxPolicy(unittest.TestCase):
    def setUp(self):
        self.current_policy = VI_LOTTERY_FROM_2026_07_01
        self.historical_policy = VI_LOTTERY_PRE_2026_07_01

    def test_current_tax_under_threshold(self):
        # 19,999,999 VND -> 0 tax
        res = calculate_lottery_tax(19999999, policy=self.current_policy)
        self.assertEqual(res["taxable_amount"], 0)
        self.assertEqual(res["tax"], 0)
        self.assertEqual(res["net"], 19999999)

    def test_current_tax_exactly_at_threshold(self):
        # 20,000,000 VND -> 0 tax
        res = calculate_lottery_tax(20000000, policy=self.current_policy)
        self.assertEqual(res["taxable_amount"], 0)
        self.assertEqual(res["tax"], 0)
        self.assertEqual(res["net"], 20000000)

    def test_current_tax_just_above_threshold(self):
        # 20,000,001 VND -> tax on 1 VND is 0.1
        res = calculate_lottery_tax(20000001, policy=self.current_policy)
        self.assertEqual(res["taxable_amount"], 1)
        self.assertAlmostEqual(res["tax"], 0.1, places=4)
        self.assertAlmostEqual(res["net"], 20000000.9, places=4)

    def test_current_tax_50m_manual_check(self):
        # 50,000,000 VND -> Taxable = 30,000,000 VND, Tax = 3,000,000 VND, Net = 47,000,000 VND
        res = calculate_lottery_tax(50000000, policy=self.current_policy)
        self.assertEqual(res["gross"], 50000000)
        self.assertEqual(res["threshold"], 20000000)
        self.assertEqual(res["taxable_amount"], 30000000)
        self.assertEqual(res["tax"], 3000000)
        self.assertEqual(res["net"], 47000000)

    def test_current_tax_120m_jackpot(self):
        # 120,000,000 VND -> Taxable = 100,000,000 VND, Tax = 10,000,000 VND, Net = 110,000,000 VND
        res = calculate_lottery_tax(120000000, policy=self.current_policy)
        self.assertEqual(res["taxable_amount"], 100000000)
        self.assertEqual(res["tax"], 10000000)
        self.assertEqual(res["net"], 110000000)

    def test_current_tax_10b_mega_jackpot(self):
        # 10,000,000,000 VND -> Taxable = 9,980,000,000 VND, Tax = 998,000,000 VND, Net = 9,002,000,000 VND
        res = calculate_lottery_tax(10000000000, policy=self.current_policy)
        self.assertEqual(res["taxable_amount"], 9980000000)
        self.assertEqual(res["tax"], 998000000)
        self.assertEqual(res["net"], 9002000000)

    def test_historical_tax_policy(self):
        # Under pre-July 2026 policy: threshold = 10,000,000 VND
        res_10m = calculate_lottery_tax(10000000, policy=self.historical_policy)
        self.assertEqual(res_10m["tax"], 0)
        self.assertEqual(res_10m["net"], 10000000)

        res_50m = calculate_lottery_tax(50000000, policy=self.historical_policy)
        self.assertEqual(res_50m["taxable_amount"], 40000000)
        self.assertEqual(res_50m["tax"], 4000000)
        self.assertEqual(res_50m["net"], 46000000)

    def test_tax_properties_and_invariants(self):
        # Properties: tax >= 0, net <= gross, net + tax == gross, monotonic
        test_values = [0, 5000, 10000000, 15000000, 20000000, 25000000, 50000000, 10000000000]
        prev_net = -1.0
        for val in test_values:
            res = calculate_lottery_tax(val, policy=self.current_policy)
            self.assertGreaterEqual(res["tax"], 0.0)
            self.assertLessEqual(res["net"], val)
            self.assertAlmostEqual(res["net"] + res["tax"], val, places=4)
            self.assertGreaterEqual(res["net"], prev_net)
            prev_net = res["net"]

if __name__ == '__main__':
    unittest.main()

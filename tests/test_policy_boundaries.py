import unittest
from datetime import date
from lotto_lab.tax_policy import (
    get_tax_policy,
    VI_LOTTERY_FROM_2026_07_01,
    VI_LOTTERY_PRE_2026_07_01
)

class TestPolicyBoundaries(unittest.TestCase):
    def test_pre_2026_07_01_boundary_date(self):
        # 2026-06-30 should select historical policy
        pol = get_tax_policy(payout_date="2026-06-30")
        self.assertEqual(pol.policy_id, "VI_LOTTERY_PRE_2026_07_01")
        self.assertEqual(pol.threshold_vnd, 10000000)

    def test_effective_2026_07_01_boundary_date(self):
        # 2026-07-01 should select current policy (Decree 253/2026/ND-CP)
        pol = get_tax_policy(payout_date="2026-07-01")
        self.assertEqual(pol.policy_id, "VI_LOTTERY_FROM_2026_07_01")
        self.assertEqual(pol.threshold_vnd, 20000000)

    def test_future_date_selects_current(self):
        # 2026-10-08 or any future date
        pol = get_tax_policy(payout_date="2026-10-08")
        self.assertEqual(pol.policy_id, "VI_LOTTERY_FROM_2026_07_01")
        self.assertEqual(pol.threshold_vnd, 20000000)

    def test_default_without_date_selects_current(self):
        pol = get_tax_policy()
        self.assertEqual(pol.policy_id, "VI_LOTTERY_FROM_2026_07_01")
        self.assertEqual(pol.threshold_vnd, 20000000)

    def test_explicit_policy_id_override(self):
        pol_hist = get_tax_policy(payout_date="2026-12-31", policy_id="VI_LOTTERY_PRE_2026_07_01")
        self.assertEqual(pol_hist.policy_id, "VI_LOTTERY_PRE_2026_07_01")
        self.assertEqual(pol_hist.threshold_vnd, 10000000)

        pol_curr = get_tax_policy(payout_date="2020-01-01", policy_id="VI_LOTTERY_FROM_2026_07_01")
        self.assertEqual(pol_curr.policy_id, "VI_LOTTERY_FROM_2026_07_01")
        self.assertEqual(pol_curr.threshold_vnd, 20000000)

    def test_invalid_date_format_fallback(self):
        # Graceful fallback to current policy on invalid date string
        pol = get_tax_policy(payout_date="not-a-date")
        self.assertEqual(pol.policy_id, "VI_LOTTERY_FROM_2026_07_01")

if __name__ == '__main__':
    unittest.main()

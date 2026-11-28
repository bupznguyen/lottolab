import unittest
from lotto_lab.ev import calculate_expected_value

class TestShareDrawGuard(unittest.TestCase):
    def test_share_draw_guard_active(self):
        # Section 7:
        # For share draw: only enable EV after exact official redistribution formula is verified.
        # Otherwise: SHARE_DRAW_EV_UNAVAILABLE_RULE_NOT_VERIFIED
        res = calculate_expected_value("power_535", draw_mode="JACKPOT_SHARE_DRAW")
        self.assertEqual(res["ev_status"], "SHARE_DRAW_EV_UNAVAILABLE_RULE_NOT_VERIFIED")
        self.assertEqual(res["net_ev_status"], "UNAVAILABLE")
        self.assertIn("message", res)

    def test_normal_draw_mode_ev_verified(self):
        # Normal draw mode calculates full EV with verified rules
        res = calculate_expected_value("power_535", draw_mode="NORMAL_DRAW", advertised_jackpot=6_000_000_000.0)
        self.assertEqual(res["ev_status"], "VERIFIED")
        self.assertEqual(res["net_ev_status"], "CALCULATED")
        self.assertGreater(res["gross_expected_payout"], 0.0)
        self.assertGreater(res["net_expected_payout_after_tax"], 0.0)
        self.assertEqual(len(res["tier_details"]), 7)

if __name__ == '__main__':
    unittest.main()

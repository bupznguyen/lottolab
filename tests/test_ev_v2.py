import unittest
import math
from lotto_lab.ev import calculate_expected_value, exact_combinatorics
from lotto_lab.game_rules import GameRule, PrizeTierRule
from lotto_lab.tax_policy import calculate_lottery_tax, VI_LOTTERY_FROM_2026_07_01, VI_LOTTERY_PRE_2026_07_01

class TestEVV2(unittest.TestCase):
    def test_ev_50m_manual_check(self):
        # Gross 50M VND -> Taxable 30M VND -> Tax 3M VND -> Net 47M VND under current law
        tax_res = calculate_lottery_tax(50000000)
        self.assertEqual(tax_res["tax"], 3000000)
        self.assertEqual(tax_res["net"], 47000000)

        # Under historical law: Gross 50M VND -> Taxable 40M VND -> Tax 4M VND -> Net 46M VND
        hist_tax = calculate_lottery_tax(50000000, payout_date="2026-06-30")
        self.assertEqual(hist_tax["tax"], 4000000)
        self.assertEqual(hist_tax["net"], 46000000)

    def test_synthetic_10_choose_2_ev_sanity(self):
        """Synthetic 10 choose 2 game (Total combinations = C(10,2) = 45).
        
        Analytical Ground Truth:
        - Total combinations: 45
        - Tier 1 (Match 2): 1 way, Prize: 50,000,000 VND
          * Probability: 1 / 45
          * Gross Prize: 50,000,000 VND
          * Tax (Decree 253/2026): 10% on (50M - 20M) = 3,000,000 VND
          * Net Prize: 47,000,000 VND
          * Gross EV component: 50,000,000 / 45 = 1,111,111.1111 VND
          * Net EV component: 47,000,000 / 45 = 1,044,444.4444 VND
        - Tier 2 (Match 1): C(2,1) * C(8,1) = 2 * 8 = 16 ways, Prize: 10,000 VND
          * Probability: 16 / 45
          * Gross Prize: 10,000 VND
          * Tax: 0 (<= 20M)
          * Net Prize: 10,000 VND
          * EV component: 160,000 / 45 = 3,555.5556 VND
        - Tier 3 (Match 0): C(8,2) = 28 ways, Prize: 0
        
        Analytical Totals:
        - Gross Expected Payout: (50,000,000 + 160,000) / 45 = 50,160,000 / 45 = 1,114,666.67 VND
        - Net Expected Payout: (47,000,000 + 160,000) / 45 = 47,160,000 / 45 = 1,048,000.00 VND
        """
        # We manually compute via exact loop matching EV engine logic
        total_combs = math.comb(10, 2)
        self.assertEqual(total_combs, 45)

        tier1_ways = 1
        tier1_gross = 50000000.0
        tier1_tax_res = calculate_lottery_tax(tier1_gross)
        tier1_net = tier1_tax_res["net"]

        tier2_ways = math.comb(2, 1) * math.comb(8, 1)
        self.assertEqual(tier2_ways, 16)
        tier2_gross = 10000.0
        tier2_tax_res = calculate_lottery_tax(tier2_gross)
        tier2_net = tier2_tax_res["net"]

        analytical_gross_ev = (tier1_ways * tier1_gross + tier2_ways * tier2_gross) / total_combs
        analytical_net_ev = (tier1_ways * tier1_net + tier2_ways * tier2_net) / total_combs

        self.assertAlmostEqual(analytical_gross_ev, 50160000.0 / 45.0, places=4)
        self.assertAlmostEqual(analytical_net_ev, 47160000.0 / 45.0, places=4)
        self.assertAlmostEqual(analytical_net_ev, 1048000.0, places=2)

    def test_ev_mega_645_calculation(self):
        # Calculate EV with base jackpot (12 Billion VND)
        ev_data = calculate_expected_value("power_645", advertised_jackpot=12000000000)
        self.assertEqual(ev_data["ev_status"], "VERIFIED")
        self.assertEqual(ev_data["tax_policy_id"], "VI_LOTTERY_FROM_2026_07_01")
        self.assertEqual(ev_data["tax_threshold_vnd"], 20000000)
        self.assertEqual(ev_data["ticket_price"], 10000)

        # Net EV must be strictly less than Gross EV because jackpot > 20M
        self.assertLess(ev_data["net_expected_payout_after_tax"], ev_data["gross_expected_payout"])
        self.assertLess(ev_data["return_to_player_net_pct"], ev_data["return_to_player_gross_pct"])

        # Check net profit EV
        expected_profit_ev = round(ev_data["net_expected_payout_after_tax"] - 10000, 2)
        self.assertEqual(ev_data["net_profit_ev"], expected_profit_ev)

    def test_ev_power_655_calculation(self):
        ev_data = calculate_expected_value(
            "power_655",
            advertised_jackpot=30000000000,
            advertised_jackpot_2=3000000000
        )
        self.assertEqual(ev_data["ev_status"], "VERIFIED")
        self.assertEqual(len(ev_data["tier_details"]), 5)

        # First tier is jackpot 1 (30B), taxable
        jp1 = ev_data["tier_details"][0]
        self.assertEqual(jp1["tier_id"], "jackpot_1")
        self.assertGreater(jp1["tax"], 0)

        # Giai nhat is 40M, taxable > 20M: tax = 10% * (40M - 20M) = 2,000,000 VND
        nhat = ev_data["tier_details"][2]
        self.assertEqual(nhat["tier_id"], "giai_nhat")
        self.assertEqual(nhat["nominal_prize"], 40000000)
        self.assertEqual(nhat["tax"], 2000000)
        self.assertEqual(nhat["after_tax_prize"], 38000000)

        # Giai nhi is 500k <= 20M: tax = 0
        nhi = ev_data["tier_details"][3]
        self.assertEqual(nhi["tier_id"], "giai_nhi")
        self.assertEqual(nhi["tax"], 0)

    def test_ev_split_winners_impact(self):
        # With 2 split winners, jackpot is halved, which reduces per-ticket jackpot EV
        ev_1 = calculate_expected_value("power_645", advertised_jackpot=100000000000, expected_split_winners=1.0)
        ev_2 = calculate_expected_value("power_645", advertised_jackpot=100000000000, expected_split_winners=2.0)

        self.assertGreater(ev_1["gross_expected_payout"], ev_2["gross_expected_payout"])
        self.assertGreater(ev_1["net_expected_payout_after_tax"], ev_2["net_expected_payout_after_tax"])

    def test_ev_power_535_verified_normal_and_share_guard(self):
        ev_norm = calculate_expected_value("power_535", advertised_jackpot=6000000000)
        self.assertEqual(ev_norm["ev_status"], "VERIFIED")
        self.assertEqual(ev_norm["net_ev_status"], "CALCULATED")
        self.assertEqual(len(ev_norm["tier_details"]), 7)

        ev_share = calculate_expected_value("power_535", draw_mode="JACKPOT_SHARE_DRAW")
        self.assertEqual(ev_share["ev_status"], "SHARE_DRAW_EV_UNAVAILABLE_RULE_NOT_VERIFIED")
        self.assertEqual(ev_share["net_ev_status"], "UNAVAILABLE")

if __name__ == '__main__':
    unittest.main()

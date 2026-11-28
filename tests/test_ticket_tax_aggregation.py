import unittest
from lotto_lab.tax_policy import (
    calculate_ticket_lottery_tax,
    VI_LOTTERY_FROM_2026_07_01
)

class TestTicketTaxAggregation(unittest.TestCase):
    def setUp(self):
        self.policy = VI_LOTTERY_FROM_2026_07_01

    def test_single_component_under_threshold(self):
        res = calculate_ticket_lottery_tax([10_000_000], policy=self.policy)
        self.assertEqual(res["gross"], 10_000_000)
        self.assertEqual(res["taxable_amount"], 0)
        self.assertEqual(res["tax"], 0)
        self.assertEqual(res["net"], 10_000_000)

    def test_single_component_exact_threshold(self):
        res = calculate_ticket_lottery_tax([20_000_000], policy=self.policy)
        self.assertEqual(res["gross"], 20_000_000)
        self.assertEqual(res["taxable_amount"], 0)
        self.assertEqual(res["tax"], 0)
        self.assertEqual(res["net"], 20_000_000)

    def test_single_component_over_threshold(self):
        res = calculate_ticket_lottery_tax([50_000_000], policy=self.policy)
        self.assertEqual(res["gross"], 50_000_000)
        self.assertEqual(res["taxable_amount"], 30_000_000)
        self.assertEqual(res["tax"], 3_000_000)
        self.assertEqual(res["net"], 47_000_000)

    def test_multiple_components_same_ticket_aggregation_exceeds_threshold(self):
        # Crucial test from Section 10:
        # Same ticket / same draw with components: [15,000,000, 10,000,000]
        # Gross = 25,000,000 VND
        # Threshold = 20,000,000 VND
        # Taxable = 5,000,000 VND
        # Tax = 500,000 VND (NOT 0 + 0 = 0)
        # Net = 24,500,000 VND
        res = calculate_ticket_lottery_tax(
            [15_000_000, 10_000_000],
            ticket_id_or_context="ticket_001",
            draw_id_or_context="draw_100",
            policy=self.policy
        )
        self.assertEqual(res["gross"], 25_000_000)
        self.assertEqual(res["threshold"], 20_000_000)
        self.assertEqual(res["taxable_amount"], 5_000_000)
        self.assertEqual(res["tax"], 500_000)
        self.assertEqual(res["net"], 24_500_000)

    def test_four_small_components_aggregating_over_threshold(self):
        # [5M, 5M, 5M, 6M] = 21M -> taxable 1M -> tax 100k -> net 20.9M
        res = calculate_ticket_lottery_tax([5_000_000, 5_000_000, 5_000_000, 6_000_000], policy=self.policy)
        self.assertEqual(res["gross"], 21_000_000)
        self.assertEqual(res["taxable_amount"], 1_000_000)
        self.assertEqual(res["tax"], 100_000)
        self.assertEqual(res["net"], 20_900_000)

    def test_two_components_aggregating_exactly_to_threshold(self):
        # [10M, 10M] = 20M -> tax 0
        res = calculate_ticket_lottery_tax([10_000_000, 10_000_000], policy=self.policy)
        self.assertEqual(res["gross"], 20_000_000)
        self.assertEqual(res["taxable_amount"], 0)
        self.assertEqual(res["tax"], 0)
        self.assertEqual(res["net"], 20_000_000)

if __name__ == '__main__':
    unittest.main()

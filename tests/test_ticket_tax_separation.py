import unittest
from lotto_lab.tax_policy import (
    calculate_ticket_lottery_tax,
    VI_LOTTERY_FROM_2026_07_01
)
from lotto_lab.ev import calculate_expected_value

class TestTicketTaxSeparation(unittest.TestCase):
    def setUp(self):
        self.policy = VI_LOTTERY_FROM_2026_07_01

    def test_separate_tickets_remain_separate_tax_contexts(self):
        # Section 10:
        # Separate tickets: ticket A = 15m, ticket B = 10m
        # Must remain separate tax contexts under statutory treatment.
        # Ticket A (15M <= 20M) -> tax = 0
        # Ticket B (10M <= 20M) -> tax = 0
        # Combined tax across the 2 tickets = 0 VND.
        res_a = calculate_ticket_lottery_tax(
            [15_000_000],
            ticket_id_or_context="ticket_A",
            draw_id_or_context="draw_101",
            policy=self.policy
        )
        res_b = calculate_ticket_lottery_tax(
            [10_000_000],
            ticket_id_or_context="ticket_B",
            draw_id_or_context="draw_101",
            policy=self.policy
        )

        self.assertEqual(res_a["tax"], 0)
        self.assertEqual(res_a["net"], 15_000_000)
        self.assertEqual(res_b["tax"], 0)
        self.assertEqual(res_b["net"], 10_000_000)
        self.assertEqual(res_a["tax"] + res_b["tax"], 0)

        # In contrast, if they were on the SAME ticket:
        res_same = calculate_ticket_lottery_tax(
            [15_000_000, 10_000_000],
            ticket_id_or_context="single_combined_ticket",
            draw_id_or_context="draw_101",
            policy=self.policy
        )
        self.assertEqual(res_same["tax"], 500_000)

    def test_multi_combination_bao_ticket_ev_guard(self):
        # Section 11:
        # For multi-combination / bao tickets:
        # Do not claim exact after-tax EV unless LottoLab can correctly group all possible prizes on the same physical ticket.
        # Returns MULTI_COMBINATION_TAX_EV_NOT_SUPPORTED rather than approximate silently.
        res = calculate_expected_value("power_645", ticket_type="BAO_7")
        self.assertEqual(res["ev_status"], "MULTI_COMBINATION_TAX_EV_NOT_SUPPORTED")
        self.assertEqual(res["net_ev_status"], "UNAVAILABLE")

if __name__ == '__main__':
    unittest.main()

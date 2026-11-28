import unittest
from lotto_lab.research_critic import ResearchCritic

class TestResearchCritic(unittest.TestCase):
    def test_leakage_detection_fatal(self):
        c = ResearchCritic.audit_experiment(100, 50, 0.2, [0.05, 0.35], "Low", 1, leakage_detected=True)
        self.assertEqual(c["verdict"], "CRITICAL_INVALID_RESULT")

    def test_negative_control_failure_fatal(self):
        c = ResearchCritic.audit_experiment(100, 50, 0.2, [0.05, 0.35], "Low", 1, negative_control_passed=False)
        self.assertEqual(c["verdict"], "METHODOLOGY_FAILURE")

    def test_ci_zero_crossing_no_edge(self):
        c = ResearchCritic.audit_experiment(100, 50, 0.01, [-0.05, 0.07], "Low", 1)
        self.assertEqual(c["verdict"], "NO_DETECTED_EDGE")

    def test_multiple_testing_flag(self):
        c = ResearchCritic.audit_experiment(100, 50, 0.05, [0.01, 0.09], "Low", attempts_count=12)
        self.assertIn("MULTIPLE_TESTING_RISK", c["flags"])

if __name__ == '__main__':
    unittest.main()

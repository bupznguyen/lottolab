import unittest
import random
from lotto_lab.research_models import RESEARCH_MODELS
from lotto_lab.diagnostics import DiagnosticsSuite
from lotto_lab.baseline import theoretical_baseline

class TestScientificSanity(unittest.TestCase):
    def test_synthetic_iid_random_dataset_shows_no_systematic_edge(self):
        """Sanity Test 1: On pure pseudo-random IID draws, no model should systematically beat random."""
        rng = random.Random(999)
        n_draws = 200
        iid_draws = [
            {"id": str(i), "date": f"2026-01-{(i%28)+1:02d}", "numbers": sorted(rng.sample(range(1, 46), 6))}
            for i in range(n_draws)
        ]

        exp_mean = theoretical_baseline("power_645")["mean_matches"] # 0.8000
        test_start = 120

        for m_id, m_info in RESEARCH_MODELS.items():
            predict_fn = m_info["predict_fn"]
            hits = []
            for t_idx in range(test_start, n_draws):
                pred = predict_fn(iid_draws[:t_idx], "power_645")
                actual = iid_draws[t_idx]["numbers"]
                hits.append(len(set(pred).intersection(actual)))

            mean_h = sum(hits) / len(hits)
            delta = mean_h - exp_mean

            # A truly broken model/methodology would create absurd deltas (> 0.5) on random data
            self.assertLess(
                delta, 0.40,
                f"Model {m_id} produced suspiciously high delta ({delta:+.4f}) on pure random noise!"
            )

    def test_synthetic_biased_dataset_detected_by_diagnostics(self):
        """Sanity Test 2: When artificial bias is intentionally introduced, diagnostics must detect it."""
        rng = random.Random(888)
        n_draws = 150
        biased_draws = []

        # Strongly bias ball 7 and ball 13 to appear in 80% of all draws
        for i in range(n_draws):
            other_balls = sorted(rng.sample([n for n in range(1, 46) if n not in (7, 13)], 4))
            biased_draws.append({
                "id": str(i),
                "date": f"2026-01-{(i%28)+1:02d}",
                "numbers": sorted([7, 13] + other_balls)
            })

        suite = DiagnosticsSuite("power_645", biased_draws)
        res = suite.run_all()

        # Diagnostics must flag anomalies on this artificially distorted dataset
        self.assertGreater(
            res["anomalies_count"], 0,
            "Diagnostics failed to detect severe artificial bias!"
        )
        self.assertEqual(res["overall_verdict"], "ANOMALIES_DETECTED_FURTHER_AUDIT_REQUIRED")

if __name__ == '__main__':
    unittest.main()

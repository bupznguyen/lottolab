import unittest
import json
import hashlib
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evaluation.evaluator import get_protocol, paired_bootstrap_ci

class TestEvaluationProtocol(unittest.TestCase):
    def test_protocol_hash_integrity(self):
        proto, proto_hash = get_protocol()
        metrics = proto.get("metrics", proto)
        self.assertIn("primary_metric", metrics)
        self.assertIn("decision_rules", proto)
        
        # Verify hash changes when modifying metrics
        tampered = json.loads(json.dumps(proto))
        tampered["primary_metric"] = "different_metric"
        tampered_hash = hashlib.sha256(json.dumps(tampered).encode("utf-8")).hexdigest()
        self.assertNotEqual(proto_hash, tampered_hash)

    def test_paired_bootstrap_deterministic(self):
        deltas = [0.1, -0.2, 0.05, 0.3, -0.15, 0.0, 0.25, -0.05]
        m1, med1, low1, high1 = paired_bootstrap_ci(deltas, resamples=1000, seed=123)
        m2, med2, low2, high2 = paired_bootstrap_ci(deltas, resamples=1000, seed=123)
        self.assertEqual(m1, m2)
        self.assertEqual(med1, med2)
        self.assertEqual(low1, low2)
        self.assertEqual(high1, high2)

if __name__ == '__main__':
    unittest.main()

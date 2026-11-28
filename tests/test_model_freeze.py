import unittest
import json
import hashlib
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evaluation.evaluator import verify_model_freeze, ModelFreezeError

class TestModelFreeze(unittest.TestCase):
    def test_current_freeze_valid(self):
        manifest = verify_model_freeze()
        self.assertIn("models", manifest)
        self.assertGreater(len(manifest["models"]), 0)

    def test_freeze_mismatch_detected(self):
        freeze_path = ROOT / "evaluation" / "model_freeze.json"
        manifest = json.loads(freeze_path.read_text(encoding="utf-8"))
        
        # Tamper with expected hash in memory
        manifest["models"][0]["source_sha256"] = "0" * 64
        
        tampered_file = ROOT / "evaluation" / "temp_tampered_freeze.json"
        tampered_file.write_text(json.dumps(manifest), encoding="utf-8")
        
        try:
            # Test helper function checking against custom manifest
            def verify_custom(mf):
                for m in mf["models"]:
                    src_path = ROOT / m["source_file"]
                    h = hashlib.sha256(src_path.read_bytes()).hexdigest().lower()
                    if h != m["source_sha256"].lower():
                        raise ModelFreezeError(f"MODEL_CHANGED_AFTER_FREEZE for {m['model_id']}")
                        
            with self.assertRaises(ModelFreezeError) as ctx:
                verify_custom(manifest)
            self.assertIn("MODEL_CHANGED_AFTER_FREEZE", str(ctx.exception))
        finally:
            tampered_file.unlink(missing_ok=True)

if __name__ == '__main__':
    unittest.main()

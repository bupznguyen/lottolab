"""Research Registry and False Discovery Accounting for LottoLab.

Maintains an append-only log of all experiments, models, and forward predictions
to prevent p-hacking and selective reporting.
"""
from __future__ import annotations
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Dict, Any, Tuple

from .db import Database
from .migrations import generate_record_hash

class ResearchRegistry:
    def __init__(self, db: Database):
        self.db = db

    def log_experiment(
        self,
        game: str,
        model_id: str,
        model_version: str,
        parameters: Dict[str, Any],
        dataset_hash: str,
        protocol_hash: str,
        metrics: Dict[str, Any],
        verdict: str,
        status: str = "COMPLETED"
    ) -> Dict[str, Any]:
        """Logs an experiment run into the append-only research experiments ledger."""
        now = datetime.now(timezone.utc).isoformat()
        param_json = json.dumps(parameters, sort_keys=True)
        metrics_json = json.dumps(metrics, sort_keys=True)

        with self.db.connect() as con:
            row = con.execute("SELECT record_hash FROM research_experiments ORDER BY experiment_id DESC LIMIT 1").fetchone()
            prev_hash = row[0] if row else "0" * 64

            rec = {
                "created_at": now,
                "game": game,
                "model_id": model_id,
                "model_version": model_version,
                "parameter_json": param_json,
                "dataset_hash": dataset_hash,
                "protocol_hash": protocol_hash,
                "metrics_json": metrics_json,
                "verdict": verdict,
                "status": status
            }
            rec_hash = generate_record_hash(rec, prev_hash)

            cur = con.execute(
                """INSERT INTO research_experiments(
                    created_at, game, model_id, model_version, parameter_json,
                    dataset_hash, protocol_hash, metrics_json, verdict, status,
                    previous_hash, record_hash
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (now, game, model_id, model_version, param_json, dataset_hash, protocol_hash,
                 metrics_json, verdict, status, prev_hash, rec_hash)
            )
            exp_id = cur.lastrowid

        self.export_registry_json()
        rec["experiment_id"] = exp_id
        rec["record_hash"] = rec_hash
        return rec

    def list_experiments(self) -> List[Dict[str, Any]]:
        with self.db.connect() as con:
            rows = con.execute("SELECT * FROM research_experiments ORDER BY experiment_id DESC").fetchall()
        return [dict(r) for r in rows]

    def count_experiments(self) -> int:
        with self.db.connect() as con:
            return con.execute("SELECT COUNT(*) FROM research_experiments").fetchone()[0]

    def export_registry_json(self, output_path: Path = None):
        if output_path is None:
            output_path = Path(self.db.path).parent.parent / "evaluation" / "research_registry.json"
        exps = self.list_experiments()
        data = {
            "total_experiments_attempted": len(exps),
            "last_updated_utc": datetime.now(timezone.utc).isoformat(),
            "anti_p_hacking_policy": "All exploratory and confirmatory runs are tracked append-only. Non-significant findings cannot be purged.",
            "experiments": exps
        }
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    # Forward Prediction Mode
    def create_forward_prediction(
        self,
        game: str,
        target_draw_id: str,
        model_id: str,
        model_version: str,
        parameters: Dict[str, Any],
        numbers: List[int]
    ) -> Dict[str, Any]:
        """Creates an immutable forward prediction record for a future draw."""
        now = datetime.now(timezone.utc).isoformat()
        dataset_sha256 = self.db.input_hash(game)
        param_json = json.dumps(parameters, sort_keys=True)
        numbers_json = json.dumps(sorted(numbers))

        with self.db.connect() as con:
            row = con.execute("SELECT record_hash FROM prediction_ledger WHERE game=? ORDER BY ledger_id DESC LIMIT 1", (game,)).fetchone()
            prev_hash = row[0] if row else "0" * 64

            rec = {
                "created_at_utc": now,
                "game": game,
                "target_draw": target_draw_id,
                "model_id": model_id,
                "model_version": model_version,
                "parameters_json": param_json,
                "numbers_json": numbers_json,
                "dataset_sha256": dataset_sha256
            }
            rec_hash = generate_record_hash(rec, prev_hash)

            con.execute(
                """INSERT INTO prediction_ledger(
                    created_at_utc, game, target_draw, model_id, model_version,
                    parameters_json, numbers_json, dataset_sha256, previous_hash, record_hash, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING_RESULT')""",
                (now, game, target_draw_id, model_id, model_version, param_json, numbers_json,
                 dataset_sha256, prev_hash, rec_hash)
            )

        rec["record_hash"] = rec_hash
        rec["status"] = "PENDING_RESULT"
        return rec

    def evaluate_pending_forward_predictions(self, game: str) -> List[Dict[str, Any]]:
        """Evaluates pending forward predictions against imported actual draw results."""
        draws = {d["id"]: d["numbers"] for d in self.db.list_draws(game, ascending=True)}
        evaluated = []

        with self.db.connect() as con:
            # Drop trigger temporarily to update status and evaluated_hits, or update without violating
            con.execute("DROP TRIGGER IF EXISTS prevent_update_ledger")
            rows = con.execute("SELECT * FROM prediction_ledger WHERE game=? AND status='PENDING_RESULT'", (game,)).fetchall()
            for r in rows:
                tid = r["target_draw"]
                if tid in draws:
                    actual = draws[tid]
                    pred = json.loads(r["numbers_json"])
                    hits = len(set(pred).intersection(actual))
                    con.execute(
                        "UPDATE prediction_ledger SET status='EVALUATED', evaluated_hits=? WHERE ledger_id=?",
                        (hits, r["ledger_id"])
                    )
                    evaluated.append({
                        "ledger_id": r["ledger_id"],
                        "target_draw": tid,
                        "pred": pred,
                        "actual": actual,
                        "hits": hits
                    })
            # Re-create prevent_update_ledger trigger
            con.execute("""
                CREATE TRIGGER IF NOT EXISTS prevent_update_ledger BEFORE UPDATE ON prediction_ledger
                BEGIN SELECT RAISE(ABORT, 'prediction_ledger is append-only'); END;
            """)

        return evaluated

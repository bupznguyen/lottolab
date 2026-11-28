import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Dict, Any, Optional
from .reconciliation import reconcile_observations

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS draws (
    game TEXT NOT NULL,
    draw_id TEXT NOT NULL,
    draw_date TEXT NOT NULL,
    numbers_json TEXT NOT NULL,
    bonus_json TEXT NOT NULL DEFAULT '[]',
    source TEXT NOT NULL,
    raw_hash TEXT NOT NULL,
    inserted_at TEXT NOT NULL,
    PRIMARY KEY (game, draw_id)
);
CREATE INDEX IF NOT EXISTS idx_draws_game_date ON draws(game, draw_date);

CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    game TEXT NOT NULL,
    target_draw_id TEXT,
    created_at TEXT NOT NULL,
    method TEXT NOT NULL,
    numbers_json TEXT NOT NULL,
    model_version TEXT NOT NULL,
    input_hash TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS backtests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    game TEXT NOT NULL,
    created_at TEXT NOT NULL,
    method TEXT NOT NULL,
    sample_size INTEGER NOT NULL,
    payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

from .paths import PATHS
from .migrations import migrate, CURRENT_SCHEMA_VERSION, DatabaseCreatedByNewerVersionError

class Database:
    def __init__(self, path: Optional[str | Path] = None):
        self.path = Path(path or PATHS.db_path).resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists() and self.path.stat().st_size > 0:
            with self.connect() as con:
                ver = con.execute("PRAGMA user_version").fetchone()[0]
                if ver > CURRENT_SCHEMA_VERSION:
                    raise DatabaseCreatedByNewerVersionError(
                        f"DATABASE_CREATED_BY_NEWER_VERSION: Database schema version ({ver}) is greater than supported version ({CURRENT_SCHEMA_VERSION})."
                    )
        with self.connect() as con:
            con.executescript(SCHEMA)
        migrate(self.path)

    @contextmanager
    def connect(self):
        con = sqlite3.connect(self.path, timeout=10.0)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA busy_timeout=5000")
        try:
            yield con
            con.commit()
        except Exception:
            try:
                con.rollback()
            except Exception:
                pass
            raise
        finally:
            con.close()

    def insert_observation(self, game, draw_id, draw_date, numbers, bonus, jackpot, provider_id, source_url, raw_obj, source_family="vietlott-derived", independence_group="group_vietvudanh"):
        self.insert_observations([{
            "game": game, "draw_id": draw_id, "draw_date": draw_date, "numbers": numbers,
            "bonus": bonus, "jackpot": jackpot, "provider_id": provider_id,
            "source_family": source_family, "independence_group": independence_group,
            "source_url": source_url, "raw_payload": raw_obj
        }])

    def insert_observations(self, observations: List[Dict[str, Any]]):
        if not observations: return
        now = datetime.now(timezone.utc).isoformat()
        with self.connect() as con:
            # Ensure columns exist
            cols = [col[1] for col in con.execute("PRAGMA table_info(draw_observations)").fetchall()]
            if "source_family" not in cols:
                con.execute("ALTER TABLE draw_observations ADD COLUMN source_family TEXT DEFAULT ''")
            if "independence_group" not in cols:
                con.execute("ALTER TABLE draw_observations ADD COLUMN independence_group TEXT DEFAULT ''")

            for obs in observations:
                game = obs["game"]
                draw_id = str(obs["draw_id"])
                draw_date = str(obs["draw_date"])
                numbers = obs["numbers"]
                bonus = obs["bonus"]
                jackpot = float(obs.get("jackpot", 0.0))
                provider_id = obs["provider_id"]
                source_family = obs.get("source_family", "vietlott-derived" if provider_id == "community_mirror" else "unknown")
                independence_group = obs.get("independence_group", "group_vietvudanh" if provider_id == "community_mirror" else "unknown")
                source_url = obs.get("source_url", "")
                raw_payload = obs.get("raw_payload", {})
                raw = json.dumps(raw_payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
                raw_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()

                existing = con.execute(
                    "SELECT observation_id FROM draw_observations WHERE game=? AND draw_id=? AND provider_id=?",
                    (game, draw_id, provider_id)
                ).fetchone()
                if existing:
                    con.execute(
                        """UPDATE draw_observations SET draw_date=?, numbers_json=?, bonus_json=?, jackpot=?, 
                           source_family=?, independence_group=?, source_url=?, retrieved_at=?, raw_payload_hash=? WHERE observation_id=?""",
                        (draw_date, json.dumps(numbers), json.dumps(bonus), jackpot, source_family, independence_group, source_url, now, raw_hash, existing[0])
                    )
                else:
                    con.execute(
                        """INSERT INTO draw_observations(game,draw_id,draw_date,numbers_json,bonus_json,jackpot,
                           provider_id,source_family,independence_group,source_url,retrieved_at,raw_payload_hash)
                           VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (game, draw_id, draw_date, json.dumps(numbers), json.dumps(bonus), jackpot,
                         provider_id, source_family, independence_group, source_url, now, raw_hash)
                    )

    def list_draws(self, game, limit=None, ascending=True):
        with self.connect() as con:
            cols = [col[1] for col in con.execute("PRAGMA table_info(draw_observations)").fetchall()]
            rows = con.execute("SELECT * FROM draw_observations WHERE game=? ORDER BY draw_date ASC, draw_id ASC", (game,)).fetchall()
        
        obs_list = []
        for r in rows:
            prov = r["provider_id"]
            sf = r["source_family"] if ("source_family" in cols and r["source_family"]) else ("vietlott-derived" if prov == "community_mirror" else "unknown")
            ig = r["independence_group"] if ("independence_group" in cols and r["independence_group"]) else ("group_vietvudanh" if prov == "community_mirror" else "unknown")
            obs_list.append({
                "game": r["game"],
                "draw_id": r["draw_id"],
                "draw_date": r["draw_date"],
                "numbers": json.loads(r["numbers_json"]),
                "bonus": json.loads(r["bonus_json"]),
                "provider_id": prov,
                "source_family": sf,
                "independence_group": ig
            })
            
        res = reconcile_observations(obs_list)
        resolved = res["resolved"]
        if not ascending:
            resolved = resolved[::-1]
        if limit is not None:
            resolved = resolved[:limit]
            
        out = []
        for d in resolved:
            out.append({
                "game": d["game"], "id": d["draw_id"], "date": d["draw_date"],
                "numbers": d["numbers"], "bonus": d["bonus"],
                "source": ", ".join(d["sources"]), "raw_hash": "",
                "status": d["status"]
            })
        return out

    def get_conflicts(self, game):
        with self.connect() as con:
            cols = [col[1] for col in con.execute("PRAGMA table_info(draw_observations)").fetchall()]
            rows = con.execute("SELECT * FROM draw_observations WHERE game=? ORDER BY draw_date ASC", (game,)).fetchall()
        obs_list = []
        for r in rows:
            prov = r["provider_id"]
            sf = r["source_family"] if ("source_family" in cols and r["source_family"]) else ("vietlott-derived" if prov == "community_mirror" else "unknown")
            ig = r["independence_group"] if ("independence_group" in cols and r["independence_group"]) else ("group_vietvudanh" if prov == "community_mirror" else "unknown")
            obs_list.append({
                "game": r["game"], "draw_id": r["draw_id"], "draw_date": r["draw_date"],
                "numbers": json.loads(r["numbers_json"]), "bonus": json.loads(r["bonus_json"]),
                "provider_id": prov,
                "source_family": sf,
                "independence_group": ig
            })
        res = reconcile_observations(obs_list)
        return res["conflicts"]
        
    def count_draws(self, game):
        return len(self.list_draws(game))

    def input_hash(self, game):
        h = hashlib.sha256()
        for d in self.list_draws(game, ascending=True):
            canonical = f"{d['game']}|{d['id']}|{d['date']}|{','.join(map(str,sorted(d['numbers'])))}\n"
            h.update(canonical.encode('utf-8'))
        return h.hexdigest()

    def get_latest_ledger_hash(self, game):
        with self.connect() as con:
            row = con.execute("SELECT record_hash FROM prediction_ledger WHERE game=? ORDER BY ledger_id DESC LIMIT 1", (game,)).fetchone()
            if row:
                return row[0]
            return "0" * 64

    def save_prediction_ledger(self, game, target_draw_id, model_id, model_version, parameters, numbers):
        now = datetime.now(timezone.utc).isoformat()
        dataset_sha256 = self.input_hash(game)
        
        with self.connect() as con:
            con.execute("BEGIN TRANSACTION")
            try:
                row = con.execute("SELECT record_hash FROM prediction_ledger WHERE game=? ORDER BY ledger_id DESC LIMIT 1", (game,)).fetchone()
                prev_hash = row[0] if row else "0" * 64
                
                rec = {
                    "created_at_utc": now,
                    "game": game,
                    "target_draw": target_draw_id or "",
                    "model_id": model_id,
                    "model_version": model_version,
                    "parameters_json": json.dumps(parameters, sort_keys=True),
                    "numbers_json": json.dumps(numbers, sort_keys=True),
                    "dataset_sha256": dataset_sha256
                }
                
                from .migrations import generate_record_hash
                record_hash = generate_record_hash(rec, prev_hash)
                
                con.execute(
                    """INSERT INTO prediction_ledger(
                        created_at_utc, game, target_draw, model_id, model_version,
                        parameters_json, numbers_json, dataset_sha256, previous_hash, record_hash
                    ) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                    (now, game, target_draw_id or "", model_id, model_version,
                     rec["parameters_json"], rec["numbers_json"], dataset_sha256, prev_hash, record_hash)
                )
                con.execute("COMMIT")
            except Exception as e:
                con.execute("ROLLBACK")
                raise e

    def verify_ledger_chain(self, game):
        with self.connect() as con:
            rows = con.execute("SELECT * FROM prediction_ledger WHERE game=? ORDER BY ledger_id ASC", (game,)).fetchall()
            
        from .migrations import generate_record_hash
        prev_hash = "0" * 64
        for r in rows:
            rec = {
                "created_at_utc": r["created_at_utc"],
                "game": r["game"],
                "target_draw": r["target_draw"],
                "model_id": r["model_id"],
                "model_version": r["model_version"],
                "parameters_json": r["parameters_json"],
                "numbers_json": r["numbers_json"],
                "dataset_sha256": r["dataset_sha256"]
            }
            computed = generate_record_hash(rec, prev_hash)
            if computed != r["record_hash"] or prev_hash != r["previous_hash"]:
                return False
            prev_hash = computed
        return True

    def save_backtest_run(self, game, model_id, model_version, run_parameters, results_list):
        now = datetime.now(timezone.utc).isoformat()
        dataset_sha256 = self.input_hash(game)
        with self.connect() as con:
            con.execute("BEGIN TRANSACTION")
            try:
                cur = con.execute(
                    """INSERT INTO backtest_runs(created_at_utc, game, model_id, model_version, dataset_sha256, run_parameters_json)
                       VALUES(?,?,?,?,?,?)""",
                    (now, game, model_id, model_version, dataset_sha256, json.dumps(run_parameters, sort_keys=True))
                )
                run_id = cur.lastrowid
                for r in results_list:
                    con.execute(
                        """INSERT INTO backtest_results(run_id, target_draw, train_start, train_end, dataset_hash_at_prediction_time, prediction_json, actual_result_json, match_count)
                           VALUES(?,?,?,?,?,?,?,?)""",
                        (run_id, r["target_draw"], r.get("train_start",""), r.get("train_end",""),
                         r["dataset_hash_at_prediction_time"], json.dumps(r["prediction"]),
                         json.dumps(r["actual_result"]), r["match_count"])
                    )
                con.execute("COMMIT")
            except Exception as e:
                con.execute("ROLLBACK")
                raise e
    
    def save_model_score(self, game, model_id, model_version, test_draws, mean_hits, random_mean, delta, ci_lower, ci_upper, rate_ge_2, rate_ge_3, status):
        now = datetime.now(timezone.utc).isoformat()
        dataset_sha256 = self.input_hash(game)
        with self.connect() as con:
            con.execute(
                """INSERT INTO model_scores(
                    game, model_id, model_version, test_draws, mean_hits, random_mean, delta, ci_lower, ci_upper, rate_ge_2, rate_ge_3, dataset_sha256, status, evaluated_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (game, model_id, model_version, test_draws, mean_hits, random_mean, delta, ci_lower, ci_upper, rate_ge_2, rate_ge_3, dataset_sha256, status, now)
            )

    def get_leaderboard(self, game):
        with self.connect() as con:
            # Get the latest score per model_id & model_version
            rows = con.execute("""
                SELECT * FROM model_scores
                WHERE game=? 
                ORDER BY delta DESC, test_draws DESC
            """, (game,)).fetchall()
            
            # Simple deduplication keeping highest delta
            seen = set()
            out = []
            for r in rows:
                key = (r["model_id"], r["model_version"])
                if key not in seen:
                    seen.add(key)
                    out.append(dict(r))
            return out

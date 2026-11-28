import sqlite3
import json
import hashlib
from pathlib import Path

CURRENT_SCHEMA_VERSION = 3

class DatabaseCreatedByNewerVersionError(Exception):
    """Raised when opening a database created by a newer version of LottoLab."""
    pass

def generate_record_hash(record: dict, previous_hash: str) -> str:
    canonical = json.dumps(record, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256((canonical + previous_hash).encode('utf-8')).hexdigest()

def migrate(db_path: Path):
    con = sqlite3.connect(db_path)
    try:
        con.row_factory = sqlite3.Row
        ver = con.execute("PRAGMA user_version").fetchone()[0]
        if ver > CURRENT_SCHEMA_VERSION:
            raise DatabaseCreatedByNewerVersionError(
                f"DATABASE_CREATED_BY_NEWER_VERSION: Database schema version ({ver}) is greater than supported version ({CURRENT_SCHEMA_VERSION})."
            )

        if ver == 0:
            c = con.execute("SELECT count(*) FROM sqlite_master WHERE type='table' AND name='draws'").fetchone()[0]
            if c > 0:
                con.execute("PRAGMA user_version = 1")
                ver = 1

        
        if ver < 2:
            con.execute("BEGIN TRANSACTION")
            try:
                con.executescript("""
                    CREATE TABLE IF NOT EXISTS providers (
                        provider_id TEXT PRIMARY KEY,
                        provider_name TEXT NOT NULL,
                        source_url TEXT,
                        is_official INTEGER DEFAULT 0
                    );
                    
                    CREATE TABLE IF NOT EXISTS draw_observations (
                        observation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        game TEXT NOT NULL,
                        draw_id TEXT,
                        draw_date TEXT NOT NULL,
                        numbers_json TEXT NOT NULL,
                        bonus_json TEXT NOT NULL DEFAULT '[]',
                        jackpot REAL,
                        provider_id TEXT NOT NULL,
                        source_url TEXT,
                        retrieved_at TEXT NOT NULL,
                        raw_payload_hash TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_obs_game_date ON draw_observations(game, draw_date);
                    
                    CREATE TABLE IF NOT EXISTS data_conflicts (
                        conflict_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        game TEXT NOT NULL,
                        draw_date TEXT NOT NULL,
                        description TEXT NOT NULL,
                        resolved INTEGER DEFAULT 0
                    );
                    
                    CREATE TABLE IF NOT EXISTS prediction_ledger (
                        ledger_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        created_at_utc TEXT NOT NULL,
                        game TEXT NOT NULL,
                        target_draw TEXT NOT NULL,
                        model_id TEXT NOT NULL,
                        model_version TEXT NOT NULL,
                        parameters_json TEXT NOT NULL,
                        numbers_json TEXT NOT NULL,
                        dataset_sha256 TEXT NOT NULL,
                        previous_hash TEXT NOT NULL,
                        record_hash TEXT NOT NULL
                    );
                    
                    -- Trigger to prevent UPDATE or DELETE on prediction_ledger
                    CREATE TRIGGER prevent_update_ledger BEFORE UPDATE ON prediction_ledger
                    BEGIN SELECT RAISE(ABORT, 'prediction_ledger is append-only'); END;
                    CREATE TRIGGER prevent_delete_ledger BEFORE DELETE ON prediction_ledger
                    BEGIN SELECT RAISE(ABORT, 'prediction_ledger is append-only'); END;
                    
                    CREATE TABLE IF NOT EXISTS backtest_runs (
                        run_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        created_at_utc TEXT NOT NULL,
                        game TEXT NOT NULL,
                        model_id TEXT NOT NULL,
                        model_version TEXT NOT NULL,
                        dataset_sha256 TEXT NOT NULL,
                        run_parameters_json TEXT NOT NULL
                    );
                    
                    CREATE TABLE IF NOT EXISTS backtest_results (
                        result_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        run_id INTEGER NOT NULL,
                        target_draw TEXT NOT NULL,
                        train_start TEXT,
                        train_end TEXT,
                        dataset_hash_at_prediction_time TEXT NOT NULL,
                        prediction_json TEXT NOT NULL,
                        actual_result_json TEXT NOT NULL,
                        match_count INTEGER NOT NULL,
                        FOREIGN KEY (run_id) REFERENCES backtest_runs(run_id)
                    );
                    
                    CREATE TABLE IF NOT EXISTS model_scores (
                        score_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        game TEXT NOT NULL,
                        model_id TEXT NOT NULL,
                        model_version TEXT NOT NULL,
                        test_draws INTEGER NOT NULL,
                        mean_hits REAL NOT NULL,
                        random_mean REAL NOT NULL,
                        delta REAL NOT NULL,
                        ci_lower REAL NOT NULL,
                        ci_upper REAL NOT NULL,
                        rate_ge_2 REAL NOT NULL,
                        rate_ge_3 REAL NOT NULL,
                        dataset_sha256 TEXT NOT NULL,
                        status TEXT NOT NULL,
                        evaluated_at TEXT NOT NULL
                    );
                """)
                
                # Migrate draws to observations
                con.execute("""
                    INSERT INTO draw_observations (
                        game, draw_id, draw_date, numbers_json, bonus_json,
                        provider_id, source_url, retrieved_at, raw_payload_hash
                    )
                    SELECT 
                        game, draw_id, draw_date, numbers_json, bonus_json,
                        'community_mirror', source, inserted_at, raw_hash
                    FROM draws
                """)
                
                # Migrate predictions to prediction_ledger
                preds = con.execute("SELECT * FROM predictions ORDER BY id").fetchall()
                prev_hash = "0" * 64
                for p in preds:
                    rec = {
                        "created_at_utc": p["created_at"],
                        "game": p["game"],
                        "target_draw": p["target_draw_id"] or "",
                        "model_id": p["method"],
                        "model_version": p["model_version"],
                        "parameters_json": "{}",
                        "numbers_json": p["numbers_json"],
                        "dataset_sha256": p["input_hash"]
                    }
                    rh = generate_record_hash(rec, prev_hash)
                    con.execute("""
                        INSERT INTO prediction_ledger (
                            created_at_utc, game, target_draw, model_id, model_version,
                            parameters_json, numbers_json, dataset_sha256, previous_hash, record_hash
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        rec["created_at_utc"], rec["game"], rec["target_draw"], rec["model_id"],
                        rec["model_version"], rec["parameters_json"], rec["numbers_json"],
                        rec["dataset_sha256"], prev_hash, rh
                    ))
                    prev_hash = rh
                
                con.execute("PRAGMA user_version = 2")
                con.execute("COMMIT")
            except Exception as e:
                con.execute("ROLLBACK")
                raise e

        if ver < 3:
            con.executescript("""
                CREATE TABLE IF NOT EXISTS research_protocols (
                    protocol_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    protocol_hash TEXT NOT NULL,
                    parameters_json TEXT NOT NULL
                );
                
                CREATE TABLE IF NOT EXISTS research_models (
                    model_id TEXT PRIMARY KEY,
                    model_name TEXT NOT NULL,
                    version TEXT NOT NULL,
                    status TEXT NOT NULL,
                    complexity TEXT NOT NULL,
                    registered_at TEXT NOT NULL
                );
                
                CREATE TABLE IF NOT EXISTS research_experiments (
                    experiment_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    game TEXT NOT NULL,
                    model_id TEXT NOT NULL,
                    model_version TEXT NOT NULL,
                    parameter_json TEXT NOT NULL,
                    dataset_hash TEXT NOT NULL,
                    protocol_hash TEXT NOT NULL,
                    metrics_json TEXT NOT NULL,
                    verdict TEXT NOT NULL,
                    status TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    record_hash TEXT NOT NULL
                );
                
                CREATE TRIGGER IF NOT EXISTS prevent_update_research_exp BEFORE UPDATE ON research_experiments
                BEGIN SELECT RAISE(ABORT, 'research_experiments is append-only'); END;
                CREATE TRIGGER IF NOT EXISTS prevent_delete_research_exp BEFORE DELETE ON research_experiments
                BEGIN SELECT RAISE(ABORT, 'research_experiments is append-only'); END;
            """)
            
            # Check prediction_ledger columns
            cols = [c[1] for c in con.execute("PRAGMA table_info(prediction_ledger)").fetchall()]
            if "status" not in cols:
                con.execute("ALTER TABLE prediction_ledger ADD COLUMN status TEXT DEFAULT 'EVALUATED'")
            if "evaluated_hits" not in cols:
                con.execute("ALTER TABLE prediction_ledger ADD COLUMN evaluated_hits INTEGER DEFAULT NULL")

            con.execute("PRAGMA user_version = 3")
            con.commit()
    finally:
        con.close()

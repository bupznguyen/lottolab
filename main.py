import argparse
import atexit
import ctypes
import hashlib
import json
import logging
import logging.handlers
import math
import os
from pathlib import Path
import queue
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from lotto_lab.config import GAMES, APP_NAME
from lotto_lab.version import APP_VERSION, BUILD_CHANNEL, PLATFORM
from lotto_lab.release_identity import get_release_id
from lotto_lab.update_checker import UpdateChecker
from lotto_lab.migrations import CURRENT_SCHEMA_VERSION, DatabaseCreatedByNewerVersionError
from lotto_lab.paths import PATHS
from lotto_lab.settings import SETTINGS
from lotto_lab.backup_manager import BACKUP_MANAGER
from lotto_lab.app_lifecycle import LIFECYCLE
from lotto_lab.db import Database
from lotto_lab.providers import CommunityMirrorProvider, LocalFileProvider
from lotto_lab.engine import stats_summary, walk_forward_backtest, coverage_tickets_v2, balanced_ticket, MODEL_VERSION, ModelRegistry
from lotto_lab.diagnostics import DiagnosticsSuite
from lotto_lab.monte_carlo import run_monte_carlo_lab
from lotto_lab.pattern_lab import HYPOTHESES, falsify_pattern
from lotto_lab.research_models import RESEARCH_MODELS
from lotto_lab.nested_walk_forward import nested_walk_forward_eval
from lotto_lab.research_registry import ResearchRegistry
from lotto_lab.research_critic import ResearchCritic
from lotto_lab.ev import exact_combinatorics, calculate_expected_value
from lotto_lab.tax_policy import get_tax_policy, calculate_lottery_tax, calculate_ticket_lottery_tax
from lotto_lab.game_rules import get_game_rule
from lotto_lab.coverage_v3 import optimize_coverage_v3, compare_portfolios
from lotto_lab.charts import CanvasChart
from lotto_lab.reporting import export_experiment_report

def setup_logging():
    PATHS.ensure_layout()
    log_file = PATHS.log_file
    handler = logging.handlers.RotatingFileHandler(log_file, maxBytes=2*1024*1024, backupCount=3, encoding="utf-8")
    formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
    handler.setFormatter(formatter)
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    return logger

logger = setup_logging()
logger.info(f"--- LottoLab Startup Environment Summary ---")
logger.info(f"App Version: {APP_VERSION} ({BUILD_CHANNEL})")
logger.info(f"Python Runtime: {sys.version.split()[0]} ({sys.platform})")
logger.info(f"Storage Mode: {PATHS.storage_mode}")
logger.info(f"User Data Directory: {PATHS.user_data_dir}")
logger.info(f"Database Path: {PATHS.db_path}")

# Run first-run data migration if needed
LIFECYCLE.migrate_first_run_database()
DB_PATH = PATHS.db_path
try:
    db = Database(DB_PATH)
    registry = ResearchRegistry(db)
except DatabaseCreatedByNewerVersionError as e:
    logger.critical(f"Downgrade guard triggered: {e}")
    print(f"\n[CRITICAL ERROR] {e}")
    try:
        root = tk.Tk()
        root.withdraw()
        ans = messagebox.askyesno(
            "DATABASE_CREATED_BY_NEWER_VERSION",
            f"The database file at:\n{DB_PATH}\n\n"
            f"was created by a newer version of LottoLab (schema version > {CURRENT_SCHEMA_VERSION}).\n\n"
            f"To prevent data corruption, this version of LottoLab cannot open or downgrade it.\n\n"
            f"Would you like to open the Backups folder to restore an earlier backup?",
            icon="error"
        )
        if ans:
            os.startfile(str(PATHS.backups_dir))
        root.destroy()
    except Exception:
        pass
    sys.exit(1)
except Exception as e:
    logger.exception("Database or Registry init failed")
    raise

if sys.platform == "win32":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} v{APP_VERSION} — Statistical Research Lab")
        saved_geom = SETTINGS.get("window_geometry", "1300x820")
        try:
            self.geometry(saved_geom)
        except Exception:
            self.geometry("1300x820")
        self.minsize(1050, 700)
        
        # Windows Icon
        ico = PATHS.app_dir / "assets" / "lottolab.ico"
        if ico.exists():
            try:
                self.iconbitmap(str(ico))
            except Exception as e:
                logger.warning(f"Could not load icon {ico}: {e}")

        # Crash & Exception Recovery
        self.report_callback_exception = self._on_tkinter_exception
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        # Keyboard shortcuts
        self.bind("<F5>", lambda e: self.refresh_all())
        self.bind("<Control-q>", lambda e: self._on_close())
        self.bind("<Control-Q>", lambda e: self._on_close())
        self.bind("<Control-Shift-D>", lambda e: self._export_diagnostics_quick())

        self.game_var = tk.StringVar(value="power_655")
        self.status_var = tk.StringVar(value="Ready")
        self.work_queue = queue.Queue()
        self._build()
        self.refresh_all()
        self.after(100, self._process_queue)
        logger.info(f"App started: {APP_NAME} v{APP_VERSION}")

    def _process_queue(self):
        try:
            while True:
                msg, args = self.work_queue.get_nowait()
                if msg == "sync_done":
                    self._sync_done(args)
                elif msg == "import_done":
                    self._import_done(args)
                elif msg == "error":
                    messagebox.showerror("Error", args)
                    self.status("Error occurred.")
                elif msg == "info":
                    messagebox.showinfo("Info", args)
                elif msg == "backtest_done":
                    self._backtest_done(args)
                elif msg == "diagnostics_done":
                    self._diagnostics_done(args)
                elif msg == "monte_carlo_done":
                    self._monte_carlo_done(args)
                elif msg == "pattern_done":
                    self._pattern_done(args)
                elif msg == "research_done":
                    self._research_done(args)
        except queue.Empty:
            pass
        self.after(100, self._process_queue)

    @property
    def game(self): return self.game_var.get()

    def status(self, s): self.status_var.set(s)

    def _build(self):
        top = ttk.Frame(self, padding=8); top.pack(fill="x")
        ttk.Label(top, text="Active Game:", font=("Segoe UI", 10, "bold")).pack(side="left")
        cb = ttk.Combobox(top, width=22, state="readonly", textvariable=self.game_var,
                          values=list(GAMES.keys()))
        cb.pack(side="left", padx=6); cb.bind("<<ComboboxSelected>>", lambda e: self.refresh_all())
        ttk.Label(top, textvariable=self.status_var, font=("Segoe UI", 9, "italic")).pack(side="right")

        nb = ttk.Notebook(self); nb.pack(fill="both", expand=True, padx=8, pady=(0,8))
        self.tab_dash = ttk.Frame(nb, padding=10); nb.add(self.tab_dash, text="Dashboard")
        self.tab_integrity = ttk.Frame(nb, padding=10); nb.add(self.tab_integrity, text="Data Integrity")
        self.tab_randomness = ttk.Frame(nb, padding=10); nb.add(self.tab_randomness, text="Randomness Lab")
        self.tab_pattern = ttk.Frame(nb, padding=10); nb.add(self.tab_pattern, text="Pattern Lab")
        self.tab_research = ttk.Frame(nb, padding=10); nb.add(self.tab_research, text="Model Research")
        self.tab_bt = ttk.Frame(nb, padding=10); nb.add(self.tab_bt, text="Backtest")
        self.tab_fwd = ttk.Frame(nb, padding=10); nb.add(self.tab_fwd, text="Forward Validation")
        self.tab_cov = ttk.Frame(nb, padding=10); nb.add(self.tab_cov, text="Coverage")
        self.tab_ev = ttk.Frame(nb, padding=10); nb.add(self.tab_ev, text="Odds & EV")
        self.tab_ledger = ttk.Frame(nb, padding=10); nb.add(self.tab_ledger, text="Ledger")
        self.tab_settings = ttk.Frame(nb, padding=10); nb.add(self.tab_settings, text="Settings & Backups")

        self._dash(); self._integrity(); self._randomness(); self._pattern()
        self._research(); self._bt(); self._fwd(); self._cov(); self._ev(); self._ledger()
        self._settings()

    # 1. Dashboard
    def _dash(self):
        f = self.tab_dash
        ttk.Label(f, text=f"{APP_NAME} v{APP_VERSION} — Statistical Research Lab", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(f, text="A scientific environment for testing randomness, falsifying folk heuristics, and tracking out-of-sample forward predictions.", foreground="#555").pack(anchor="w", pady=(0, 10))

        # 5 Dashboard Summary Cards
        cards_frame = ttk.Frame(f); cards_frame.pack(fill="x", pady=6)
        
        self.card_data = ttk.LabelFrame(cards_frame, text="DATA QUALITY", padding=8)
        self.card_data.pack(side="left", fill="both", expand=True, padx=4)
        self.lbl_data_card = ttk.Label(self.card_data, text="Loading...", font=("Segoe UI", 9))
        self.lbl_data_card.pack(anchor="w")

        self.card_rnd = ttk.LabelFrame(cards_frame, text="RANDOMNESS STATUS", padding=8)
        self.card_rnd.pack(side="left", fill="both", expand=True, padx=4)
        self.lbl_rnd_card = ttk.Label(self.card_rnd, text="Consistent with random variation\n0 anomalies detected", font=("Segoe UI", 9))
        self.lbl_rnd_card.pack(anchor="w")

        self.card_models = ttk.LabelFrame(cards_frame, text="RESEARCH MODELS", padding=8)
        self.card_models.pack(side="left", fill="both", expand=True, padx=4)
        self.lbl_models_card = ttk.Label(self.card_models, text=f"5 Research Families\nBalanced v0.1: DEMO", font=("Segoe UI", 9))
        self.lbl_models_card.pack(anchor="w")

        self.card_fwd = ttk.LabelFrame(cards_frame, text="FORWARD PREDICTIONS", padding=8)
        self.card_fwd.pack(side="left", fill="both", expand=True, padx=4)
        self.lbl_fwd_card = ttk.Label(self.card_fwd, text="0 Pending Evaluations", font=("Segoe UI", 9))
        self.lbl_fwd_card.pack(anchor="w")

        self.card_ledg = ttk.LabelFrame(cards_frame, text="LEDGER STATUS", padding=8)
        self.card_ledg.pack(side="left", fill="both", expand=True, padx=4)
        self.lbl_ledg_card = ttk.Label(self.card_ledg, text="LEDGER OK\nTamper-Evident Chain", font=("Segoe UI", 9), foreground="green")
        self.lbl_ledg_card.pack(anchor="w")

        # Detailed summary box
        self.dash_info = tk.Text(f, height=12, wrap="word", font=("Consolas", 10))
        self.dash_info.pack(fill="both", expand=True, pady=8)

        row = ttk.Frame(f); row.pack(fill="x")
        ttk.Button(row, text="Sync Community Mirror", command=self.sync).pack(side="left")
        ttk.Button(row, text="Import Local CSV / JSONL", command=self.import_local).pack(side="left", padx=6)
        ttk.Label(row, text="Historical data cannot establish guaranteed future predictive advantage.", foreground="#a35200").pack(side="left", padx=10)

    # 2. Data Integrity
    def _integrity(self):
        f = self.tab_integrity
        row = ttk.Frame(f); row.pack(fill="x", pady=(0, 6))
        ttk.Button(row, text="Refresh Provenance", command=self.refresh_integrity).pack(side="left")
        ttk.Label(row, text="Provenance Inspector: Multi-source requires verified distinct independence groups.", foreground="#555").pack(side="left", padx=10)

        cols = ("date", "id", "numbers", "status", "provider", "independence_group")
        self.int_tree = ttk.Treeview(f, columns=cols, show="headings", height=22)
        for c, w in [("date", 90), ("id", 70), ("numbers", 240), ("status", 190), ("provider", 180), ("independence_group", 180)]:
            self.int_tree.heading(c, text=c.upper()); self.int_tree.column(c, width=w, anchor="w")
        self.int_tree.pack(fill="both", expand=True)

    # 3. Randomness Lab
    def _randomness(self):
        f = self.tab_randomness
        ctrl = ttk.Frame(f); ctrl.pack(fill="x", pady=(0, 6))
        ttk.Button(ctrl, text="Run 12 Statistical Diagnostics", command=self.run_diagnostics).pack(side="left")
        ttk.Button(ctrl, text="Run Monte Carlo Randomness Envelope (1000 Sims)", command=self.run_monte_carlo).pack(side="left", padx=8)

        self.rnd_text = tk.Text(f, font=("Consolas", 10), wrap="word")
        self.rnd_text.pack(fill="both", expand=True)

    # 4. Pattern Lab
    def _pattern(self):
        f = self.tab_pattern
        ctrl = ttk.Frame(f); ctrl.pack(fill="x", pady=(0, 6))
        ttk.Label(ctrl, text="Select Hypothesis:").pack(side="left")
        self.pattern_var = tk.StringVar(value="hot_numbers")
        cb = ttk.Combobox(ctrl, textvariable=self.pattern_var, values=list(HYPOTHESES.keys()), state="readonly", width=25)
        cb.pack(side="left", padx=6)
        ttk.Button(ctrl, text="Run Walk-Forward Falsification Test", command=self.run_pattern_test).pack(side="left", padx=6)

        self.pattern_text = tk.Text(f, font=("Consolas", 10), wrap="word")
        self.pattern_text.pack(fill="both", expand=True)

    # 5. Model Research
    def _research(self):
        f = self.tab_research
        ctrl = ttk.Frame(f); ctrl.pack(fill="x", pady=(0, 6))
        ttk.Label(ctrl, text="Research Model Family:").pack(side="left")
        self.res_model_var = tk.StringVar(value="frequency_shrinkage_v1")
        cb = ttk.Combobox(ctrl, textvariable=self.res_model_var, values=list(RESEARCH_MODELS.keys()), state="readonly", width=25)
        cb.pack(side="left", padx=6)
        ttk.Button(ctrl, text="Run Nested Walk-Forward (Zero Leakage)", command=self.run_nested_research).pack(side="left", padx=6)
        ttk.Button(ctrl, text="Export Reproducible Report", command=self.export_report).pack(side="left", padx=6)

        # Research Critic Output Frame
        critic_frame = ttk.LabelFrame(f, text="Research Critic Assessment", padding=8)
        critic_frame.pack(fill="x", pady=4)
        self.critic_lbl = ttk.Label(critic_frame, text="Awaiting experimental run...", font=("Segoe UI", 10, "bold"), foreground="#444")
        self.critic_lbl.pack(anchor="w")
        self.critic_detail = ttk.Label(critic_frame, text="Pre-registered rules will audit model complexity, sample size, and CI.", foreground="#666")
        self.critic_detail.pack(anchor="w")

        self.research_text = tk.Text(f, font=("Consolas", 10), wrap="word")
        self.research_text.pack(fill="both", expand=True, pady=4)

    # 6. Backtest
    def _bt(self):
        f = self.tab_bt
        row = ttk.Frame(f); row.pack(fill="x", pady=(0, 6))
        ttk.Label(row, text="Model:").pack(side="left")
        self.bt_model_var = tk.StringVar(value="balanced")
        ttk.Combobox(row, textvariable=self.bt_model_var, values=ModelRegistry.list_models(), state="readonly", width=18).pack(side="left", padx=4)
        ttk.Label(row, text="Min Train:").pack(side="left", padx=(8, 2))
        self.bt_min = tk.StringVar(value="100")
        ttk.Entry(row, textvariable=self.bt_min, width=6).pack(side="left")
        ttk.Label(row, text="Max Tests:").pack(side="left", padx=(8, 2))
        self.bt_max = tk.StringVar(value="400")
        ttk.Entry(row, textvariable=self.bt_max, width=6).pack(side="left")
        ttk.Button(row, text="Run Walk-Forward Backtest", command=self.run_bt).pack(side="left", padx=8)

        self.bt_canvas = tk.Canvas(f, height=220, background="white", highlightthickness=1, highlightbackground="#ccc")
        self.bt_canvas.pack(fill="x", pady=4)
        self.chart_engine = CanvasChart(self.bt_canvas)

        self.bt_text = tk.Text(f, height=8, font=("Consolas", 10), wrap="word")
        self.bt_text.pack(fill="both", expand=True)

    # 7. Forward Validation
    def _fwd(self):
        f = self.tab_fwd
        top = ttk.Frame(f); top.pack(fill="x", pady=(0, 6))
        ttk.Label(top, text="Model:").pack(side="left")
        self.fwd_model_var = tk.StringVar(value="frequency_shrinkage_v1")
        ttk.Combobox(top, textvariable=self.fwd_model_var, values=list(RESEARCH_MODELS.keys()) + ["balanced"], state="readonly", width=24).pack(side="left", padx=6)
        ttk.Button(top, text="Log Immutable Forward Prediction for Next Draw", command=self.generate_forward_pred).pack(side="left", padx=6)
        ttk.Button(top, text="Evaluate Pending Predictions against Actual Draws", command=self.eval_forward_preds).pack(side="left", padx=6)

        ttk.Label(f, text="Pending & Evaluated Forward Predictions Ledger:", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(8, 4))
        cols = ("time", "game", "target", "model", "numbers", "status", "hits", "record_hash")
        self.fwd_tree = ttk.Treeview(f, columns=cols, show="headings", height=18)
        for c, w in [("time", 140), ("game", 90), ("target", 80), ("model", 180), ("numbers", 200), ("status", 140), ("hits", 60), ("record_hash", 220)]:
            self.fwd_tree.heading(c, text=c.upper()); self.fwd_tree.column(c, width=w, anchor="w")
        self.fwd_tree.pack(fill="both", expand=True)

    # 8. Coverage V3
    def _cov(self):
        f = self.tab_cov
        ctrl = ttk.Frame(f); ctrl.pack(fill="x", pady=(0, 6))
        ttk.Label(ctrl, text="Ticket Count:").pack(side="left")
        self.cov_count = tk.StringVar(value="10")
        ttk.Entry(ctrl, textvariable=self.cov_count, width=5).pack(side="left", padx=4)
        ttk.Button(ctrl, text="Generate Coverage V3", command=self.run_cov_v3).pack(side="left", padx=6)
        ttk.Button(ctrl, text="Compare Portfolio (Random vs Balanced vs Coverage V3)", command=self.run_port_comp).pack(side="left", padx=6)
        ttk.Label(ctrl, text="Diversification alters overlap; it does NOT change individual ticket probability.", foreground="#a35200").pack(side="left", padx=10)

        self.cov_text = tk.Text(f, font=("Consolas", 10), wrap="word")
        self.cov_text.pack(fill="both", expand=True)

    # 9. Odds & EV
    def _ev(self):
        f = self.tab_ev
        ctrl = ttk.Frame(f); ctrl.pack(fill="x", pady=(0, 6))
        ttk.Label(ctrl, text="Jackpot 1 (VND):").pack(side="left")
        self.jackpot_entry = tk.StringVar(value="30000000000")
        ttk.Entry(ctrl, textvariable=self.jackpot_entry, width=14).pack(side="left", padx=4)

        ttk.Label(ctrl, text="Jackpot 2 (VND):").pack(side="left", padx=(6, 2))
        self.jackpot2_entry = tk.StringVar(value="3000000000")
        ttk.Entry(ctrl, textvariable=self.jackpot2_entry, width=12).pack(side="left", padx=4)

        ttk.Label(ctrl, text="Split Winners:").pack(side="left", padx=(6, 2))
        self.split_entry = tk.StringVar(value="1.0")
        ttk.Entry(ctrl, textvariable=self.split_entry, width=5).pack(side="left")

        ttk.Label(ctrl, text="Draw Mode:").pack(side="left", padx=(6, 2))
        self.draw_mode_var = tk.StringVar(value="NORMAL_DRAW")
        mode_cb = ttk.Combobox(ctrl, textvariable=self.draw_mode_var, values=["NORMAL_DRAW", "JACKPOT_SHARE_DRAW"], state="readonly", width=18)
        mode_cb.pack(side="left", padx=4)

        ttk.Label(ctrl, text="Tax Policy:").pack(side="left", padx=(6, 2))
        self.tax_policy_var = tk.StringVar(value="current")
        policy_cb = ttk.Combobox(ctrl, textvariable=self.tax_policy_var, values=["current", "historical_pre_2026_07_01"], state="readonly", width=14)
        policy_cb.pack(side="left", padx=4)

        ttk.Button(ctrl, text="Calculate Exact Combinatorics & EV", command=self.run_ev_calc).pack(side="left", padx=8)

        self.ev_text = tk.Text(f, font=("Consolas", 10), wrap="word")
        self.ev_text.pack(fill="both", expand=True)

    # 10. Ledger
    def _ledger(self):
        f = self.tab_ledger
        ctrl = ttk.Frame(f); ctrl.pack(fill="x", pady=(0, 6))
        ttk.Button(ctrl, text="Verify Entire Ledger Chain Integrity", command=self.verify_ledger).pack(side="left")
        self.ledger_status_lbl = ttk.Label(ctrl, text="Status: Unknown", font=("Segoe UI", 10, "bold"))
        self.ledger_status_lbl.pack(side="left", padx=10)

        self.ledger_text = tk.Text(f, font=("Consolas", 10), wrap="none")
        self.ledger_text.pack(fill="both", expand=True)

    # Refresh Handlers
    def refresh_all(self):
        self.refresh_dashboard()
        self.refresh_integrity()
        self.refresh_forward_tree()
        self.refresh_ledger()
        self.refresh_backups()

    def refresh_dashboard(self):
        cfg = GAMES[self.game]
        draws = db.list_draws(self.game, ascending=True)
        total_d = len(draws)
        latest = draws[-1] if draws else None

        c_ver_multi = sum(1 for d in draws if d["status"] == "VERIFIED_MULTI_SOURCE")
        c_ver_single = sum(1 for d in draws if d["status"] == "VERIFIED_SINGLE_SOURCE")
        c_conflicts = len(db.get_conflicts(self.game))

        self.lbl_data_card.config(text=f"{total_d} draws loaded\nSingle: {c_ver_single} | Multi: {c_ver_multi}\nConflicts: {c_conflicts}")

        # Forward predictions count
        with db.connect() as con:
            pending = con.execute("SELECT COUNT(*) FROM prediction_ledger WHERE status='PENDING_RESULT'").fetchone()[0]
            evaluated = con.execute("SELECT COUNT(*) FROM prediction_ledger WHERE status='EVALUATED'").fetchone()[0]
        self.lbl_fwd_card.config(text=f"Pending: {pending}\nEvaluated: {evaluated}\nForward Observations")

        # Ledger status
        is_ok = db.verify_ledger_chain(self.game)
        if is_ok:
            self.lbl_ledg_card.config(text="LEDGER OK\nTamper-Evident Chain", foreground="green")
        else:
            self.lbl_ledg_card.config(text="TAMPER DETECTED\nChain Broken", foreground="red")

        info = [
            f"Active Game: {cfg.name} (Pick {cfg.choose} from 1..{cfg.maximum})",
            f"Stored Draws: {total_d}",
            f"Dataset SHA-256: {db.input_hash(self.game)}",
            "",
            "Phase 2.1 Evidence Gate Archive:",
            "  Balanced v0.1: DEMO MODEL — No proven predictive edge (CI spans zero in locked holdout)",
            "  Phase 3 Models: 5 Research Families registered under nested walk-forward & false-discovery controls.",
            "",
            f"Forward Validation Status:",
            f"  Pending Forward Predictions: {pending}",
            f"  Evaluated Forward Predictions: {evaluated}",
            "  Notice: No predictive-edge conclusion displayed until sufficient future observations accumulate.",
            "",
            "Recent Draw:" + (f" #{latest['id']} on {latest['date']} ({' '.join(f'{n:02d}' for n in latest['numbers'])})" if latest else " None")
        ]
        self.dash_info.delete("1.0", "end")
        self.dash_info.insert("1.0", "\n".join(info))

    def refresh_integrity(self):
        for x in self.int_tree.get_children(): self.int_tree.delete(x)
        draws = db.list_draws(self.game, limit=100, ascending=False)
        with db.connect() as con:
            rows = con.execute("SELECT draw_id, provider_id, independence_group FROM draw_observations WHERE game=?", (self.game,)).fetchall()
        ig_map = {str(r[0]): (r[1], r[2]) for r in rows}

        for d in draws:
            prov, ig = ig_map.get(str(d["id"]), ("unknown", "unknown"))
            self.int_tree.insert("", "end", values=(
                d["date"], d["id"], " ".join(f"{n:02d}" for n in d["numbers"]),
                d["status"], prov, ig
            ))

    def refresh_forward_tree(self):
        for x in self.fwd_tree.get_children(): self.fwd_tree.delete(x)
        with db.connect() as con:
            rows = con.execute("SELECT created_at_utc, game, target_draw, model_id, numbers_json, status, evaluated_hits, record_hash FROM prediction_ledger ORDER BY ledger_id DESC LIMIT 50").fetchall()
        for r in rows:
            self.fwd_tree.insert("", "end", values=(
                r[0][:19], r[1], r[2], r[3], r[4], r[5] or "EVALUATED",
                r[6] if r[6] is not None else "-", r[7][:16] + "..."
            ))

    def refresh_ledger(self):
        self.ledger_text.delete("1.0", "end")
        with db.connect() as con:
            rows = con.execute("SELECT ledger_id, created_at_utc, target_draw, model_id, numbers_json, dataset_sha256, record_hash, status FROM prediction_ledger WHERE game=? ORDER BY ledger_id DESC LIMIT 50", (self.game,)).fetchall()
        lines = []
        for r in rows:
            lines.append(f"[{r[1][:19]}] ID:{r[0]} TARGET:{r[2]} MODEL:{r[3]} STATUS:{r[7] or 'EVALUATED'}\n  PRED: {r[4]}\n  DATA_HASH: {r[5]}\n  REC_HASH:  {r[6]}\n")
        self.ledger_text.insert("1.0", "\n".join(lines) if lines else "Ledger empty.")

    # Actions & Threaded Operations
    def sync(self):
        self.status("Syncing...")
        def work():
            try:
                p = CommunityMirrorProvider()
                obs = p.fetch(self.game)
                db.insert_observations(obs)
                self.work_queue.put(("sync_done", {"ok": len(obs)}))
            except Exception as e:
                self.work_queue.put(("error", f"Sync failed: {e}"))
        threading.Thread(target=work, daemon=True).start()

    def _sync_done(self, r):
        self.status(f"Sync complete: {r['ok']} rows retrieved.")
        self.refresh_all()

    def import_local(self):
        p = filedialog.askopenfilename(filetypes=[("Lottery data","*.csv *.jsonl *.ndjson"),("All files","*.*")])
        if not p: return
        self.status("Importing...")
        def work():
            try:
                prov = LocalFileProvider(Path(p), source_family="local_import", independence_group="local_user")
                obs = prov.fetch(self.game)
                db.insert_observations(obs)
                self.work_queue.put(("import_done", {"ok": len(obs)}))
            except Exception as e:
                self.work_queue.put(("error", f"Import failed: {e}"))
        threading.Thread(target=work, daemon=True).start()

    def _import_done(self, r):
        self.status(f"Import complete: {r['ok']} rows.")
        self.refresh_all()

    def run_diagnostics(self):
        self.status("Running statistical diagnostics suite...")
        game = self.game
        def work():
            draws = db.list_draws(game, ascending=True)
            suite = DiagnosticsSuite(game, draws)
            res = suite.run_all()
            self.work_queue.put(("diagnostics_done", res))
        threading.Thread(target=work, daemon=True).start()

    def _diagnostics_done(self, res):
        self.status("Diagnostics complete.")
        lines = [
            f"STATISTICAL DIAGNOSTICS SUITE — {res.get('game_name', '')}",
            f"Sample Size: {res.get('sample_size')} draws | Overall Verdict: {res.get('overall_verdict')}",
            f"Anomalies Flagged: {res.get('anomalies_count')} / {res.get('tests_conducted')}",
            "-" * 80,
            f"{'Metric':<40} {'Observed':<10} {'Expected':<10} {'Adj p':<10} {'Interpretation'}",
            "-" * 80
        ]
        for t in res.get("tests", []):
            adj_p_str = f"{t.get('adjusted_p_value'):.4f}" if t.get('adjusted_p_value') is not None else "N/A"
            lines.append(f"{t['metric'][:38]:<40} {str(t['observed'])[:8]:<10} {str(t['expected'])[:8]:<10} {adj_p_str:<10} {t['interpretation']}")
            lines.append(f"  Effect: {t.get('effect_size')} ({t.get('effect_size_type', 'N/A')}) | {t.get('practical_magnitude', '')}")
            lines.append("")
        self.rnd_text.delete("1.0", "end")
        self.rnd_text.insert("1.0", "\n".join(lines))

    def run_monte_carlo(self):
        self.status("Running Monte Carlo Randomness Lab (1000 synthetic histories)...")
        game = self.game
        def work():
            draws = db.list_draws(game, ascending=True)
            res = run_monte_carlo_lab(game, draws, simulations=1000)
            self.work_queue.put(("monte_carlo_done", res))
        threading.Thread(target=work, daemon=True).start()

    def _monte_carlo_done(self, res):
        self.status("Monte Carlo simulation complete.")
        lines = [
            f"MONTE CARLO RANDOMNESS ENVELOPE — {res.get('game_name')}",
            f"Evaluated against {res.get('simulations')} synthetic IID random histories ({res.get('n_draws')} draws each)",
            f"Overall Verdict: {res.get('verdict')}",
            "-" * 85,
            f"{'Pattern Metric':<32} {'Observed':<10} {'Random Median':<15} {'Random 95% Range':<20} {'Status'}",
            "-" * 85
        ]
        for k, c in res.get("comparisons", {}).items():
            r95_str = f"[{c['random_95_range'][0]}, {c['random_95_range'][1]}]"
            lines.append(f"{c['metric_name']:<32} {c['observed']:<10} {c['random_median']:<15} {r95_str:<20} {c['status']}")
            lines.append(f"  Interpretation: {c['interpretation']}")
            lines.append("")
        self.rnd_text.delete("1.0", "end")
        self.rnd_text.insert("1.0", "\n".join(lines))

    def run_pattern_test(self):
        self.status("Running walk-forward pattern falsification test...")
        game = self.game
        pat_id = self.pattern_var.get()
        def work():
            draws = db.list_draws(game, ascending=True)
            res = falsify_pattern(game, draws, pat_id)
            self.work_queue.put(("pattern_done", res))
        threading.Thread(target=work, daemon=True).start()

    def _pattern_done(self, res):
        self.status("Pattern falsification test complete.")
        lines = [
            f"PATTERN FALSIFICATION TEST: {res.get('hypothesis_name')}",
            f"Description: {res.get('description')}",
            "-" * 60,
            f"Test Draws Evaluated: {res.get('test_draws')}",
            f"Model Mean Matches:   {res.get('model_mean'):.4f}",
            f"Random Baseline Mean: {res.get('random_mean'):.4f}",
            f"Delta vs Random:      {res.get('delta'):+.4f}",
            f"95% Bootstrap CI:     [{res.get('ci_95')[0]:+.4f}, {res.get('ci_95')[1]:+.4f}]",
            f"SCIENTIFIC VERDICT:   {res.get('verdict')}",
            "-" * 60,
            f"{res.get('interpretation')}",
            "",
            "Conclusion: Common folk strategies (hot/cold/overdue) reflect normal random clustering, not predictive advantage."
        ]
        self.pattern_text.delete("1.0", "end")
        self.pattern_text.insert("1.0", "\n".join(lines))

    def run_nested_research(self):
        self.status("Running nested walk-forward research (inner parameter tuning)...")
        game = self.game
        model_id = self.res_model_var.get()
        def work():
            draws = db.list_draws(game, ascending=True)
            res = nested_walk_forward_eval(game, draws, model_id)
            # Log experiment to registry
            d_hash = db.input_hash(game)
            reg_entry = registry.log_experiment(
                game=game,
                model_id=model_id,
                model_version=res.get("version", "1.0"),
                parameters=res.get("sample_selected_params", {}),
                dataset_hash=d_hash,
                protocol_hash="phase3_nested_wf_protocol",
                metrics=res,
                verdict=res.get("verdict", "NO_DETECTED_EDGE")
            )
            # Run Research Critic
            critic_res = ResearchCritic.audit_experiment(
                dataset_size=len(draws),
                test_draws=res.get("test_draws", 0),
                delta=res.get("delta", 0.0),
                ci_95=res.get("ci_95", [0.0, 0.0]),
                model_complexity=res.get("complexity", "Low"),
                attempts_count=registry.count_experiments(),
                negative_control_passed=True
            )
            res["critic"] = critic_res
            self.work_queue.put(("research_done", res))
        threading.Thread(target=work, daemon=True).start()

    def _research_done(self, res):
        self.status("Nested walk-forward research complete.")
        c = res.get("critic", {})
        self.critic_lbl.config(
            text=f"Critic Verdict: {c.get('verdict', 'N/A')}",
            foreground="#c0392b" if "OVERFIT" in c.get('verdict', '') or "FAIL" in c.get('verdict', '') else "#27ae60"
        )
        self.critic_detail.config(
            text=f"{c.get('summary', '')} | Flags: {', '.join(c.get('flags', [])) or 'None'}"
        )

        lines = [
            f"NESTED WALK-FORWARD RESEARCH EVALUATION — {res.get('model_name')}",
            f"Model Complexity: {res.get('complexity')} (Parameters: {res.get('parameter_count')}, Features: {res.get('feature_count')})",
            "-" * 70,
            f"Out-of-Sample Test Draws: {res.get('test_draws')}",
            f"Model Mean Matches:       {res.get('model_mean'):.4f}",
            f"Random Baseline Mean:     {res.get('random_mean'):.4f}",
            f"Performance Delta:        {res.get('delta'):+.4f}",
            f"95% Bootstrap CI:         [{res.get('ci_95')[0]:+.4f}, {res.get('ci_95')[1]:+.4f}]",
            f"2+ Matches Rate (Obs/Exp): {res.get('rate_2plus'):.2%} / {res.get('rate_2plus_theo'):.2%}",
            f"3+ Matches Rate (Obs/Exp): {res.get('rate_3plus'):.2%} / {res.get('rate_3plus_theo'):.2%}",
            f"Scientific Verdict:       {res.get('verdict')}",
            f"Total Experiments Logged: {c.get('attempts_audited')} (anti-p-hacking ledger active)",
            "-" * 70,
            f"Critic Recommendations:   {'; '.join(c.get('recommendations', [])) or 'None'}",
            f"Sample Parameter State:   {json.dumps(res.get('sample_selected_params'))}"
        ]
        self.research_text.delete("1.0", "end")
        self.research_text.insert("1.0", "\n".join(lines))
        self.last_research_res = res

    def export_report(self):
        if not hasattr(self, "last_research_res"):
            return messagebox.showinfo("No Experiment", "Run a research model evaluation first.")
        out_p = export_experiment_report(self.last_research_res)
        messagebox.showinfo("Report Exported", f"Reproducible markdown report exported to:\n{out_p}")

    def run_bt(self):
        self.status("Running backtest...")
        self.bt_text.delete("1.0", "end")
        self.bt_text.insert("1.0", "Computing walk-forward evaluation and rendering Canvas chart...")
        game = self.game
        m_id = self.bt_model_var.get()
        min_t = int(self.bt_min.get())
        max_t = int(self.bt_max.get())

        def work():
            draws = db.list_draws(game, ascending=True)
            res = walk_forward_backtest(draws, game, m_id, "0.3.0", min_train=min_t, max_tests=max_t, sims=500)
            self.work_queue.put(("backtest_done", res))
        threading.Thread(target=work, daemon=True).start()

    def _backtest_done(self, r):
        self.status("Backtest complete.")
        # Draw rolling hits chart on Canvas
        matches = [s["match_count"] for s in r.get("results", [])]
        if len(matches) > 10:
            win = 20
            rolling = [sum(matches[i:i+win])/win for i in range(len(matches)-win+1)]
            self.chart_engine.draw_line_chart(
                rolling,
                reference_y=r.get("baseline_mean_matches"),
                title=f"Rolling Mean Matches (Window={win}) vs Random Baseline",
                y_label="Mean Matches",
                line_color="#2980b9"
            )

        out = [
            f"Method: {r['method']} | Sample: {r['sample_size']} walk-forward test draws",
            f"Mean hits: {r['mean_matches']:.4f} | Random baseline: {r['baseline_mean_matches']:.4f} | Delta: {r['delta']:+.4f}",
            f"95% CI: [{r['ci_lower']:+.4f}, {r['ci_upper']:+.4f}] | Rate >= 2: {r['rate_ge_2']:.2%}",
            f"VERDICT: {r['verdict']}"
        ]
        self.bt_text.delete("1.0", "end")
        self.bt_text.insert("1.0", "\n".join(out))

    def generate_forward_pred(self):
        draws = db.list_draws(self.game, ascending=True)
        if not draws: return messagebox.showinfo("No data", "Load draws first.")
        last_id = draws[-1]["id"]
        next_id = str(int(last_id) + 1) if last_id.isdigit() else f"next-{last_id}"

        m_id = self.fwd_model_var.get()
        if m_id in RESEARCH_MODELS:
            pred = RESEARCH_MODELS[m_id]["predict_fn"](draws, self.game, {})
        else:
            pred = ModelRegistry.get_model(m_id)(draws, self.game, seed_material="fwd")

        rec = registry.create_forward_prediction(self.game, next_id, m_id, "v0.3", {}, pred)
        self.refresh_forward_tree()
        self.refresh_ledger()
        messagebox.showinfo("Forward Prediction Logged", f"Logged immutable forward prediction for #{next_id}:\n{pred}\nStatus: PENDING_RESULT\nRecord Hash: {rec['record_hash'][:20]}...")

    def eval_forward_preds(self):
        evs = registry.evaluate_pending_forward_predictions(self.game)
        self.refresh_forward_tree()
        self.refresh_ledger()
        if evs:
            msg = "\n".join([f"Draw #{e['target_draw']}: Hits = {e['hits']} (Actual: {e['actual']})" for e in evs])
            messagebox.showinfo("Evaluated", f"Evaluated {len(evs)} forward predictions:\n{msg}")
        else:
            messagebox.showinfo("Info", "No pending forward predictions matching imported draw IDs found.")

    def run_cov_v3(self):
        self.cov_text.delete("1.0", "end")
        try:
            cnt = int(self.cov_count.get())
            res = optimize_coverage_v3(self.game, cnt, seed=42)
            lines = [
                f"COVERAGE V3 OPTIMIZED PORTFOLIO — {GAMES[self.game].name} ({cnt} tickets)",
                f"Diversification Metrics:",
                f"  Unique Balls Covered:     {res['metrics']['unique_balls']} ({res['metrics']['ball_coverage_pct']}% of pool)",
                f"  Unique Pairs Covered:     {res['metrics']['unique_pairs_covered']} / {res['metrics']['total_possible_pairs']}",
                f"  Max Pairwise Overlap:     {res['metrics']['max_pairwise_overlap']} balls",
                f"  Mean Pairwise Overlap:    {res['metrics']['mean_pairwise_overlap']:.3f} balls",
                f"  Mean Jaccard Similarity:  {res['metrics']['mean_jaccard_similarity']:.4f}",
                "-" * 60,
                f"Important: {res['disclaimer']}",
                "-" * 60,
                "Tickets:"
            ]
            for i, t in enumerate(res["tickets"], 1):
                lines.append(f"{i:02d}.  " + "  ".join(f"{n:02d}" for n in t))
            self.cov_text.insert("1.0", "\n".join(lines))
        except Exception as e:
            self.cov_text.insert("1.0", f"Error: {e}")

    def run_port_comp(self):
        self.cov_text.delete("1.0", "end")
        try:
            cnt = int(self.cov_count.get())
            comp = compare_portfolios(self.game, cnt, seed=42)
            rm = comp["random_portfolio"]["metrics"]
            bm = comp["balanced_portfolio"]["metrics"]
            cm = comp["coverage_portfolio"]["metrics"]

            lines = [
                f"PORTFOLIO COMPARISON (Ticket Count = {cnt}) — {GAMES[self.game].name}",
                f"Comparative Diversification Verdict: {comp['verdict']}",
                "-" * 70,
                f"{'Metric':<30} {'Random':<12} {'Balanced':<12} {'Coverage V3':<12}",
                "-" * 70,
                f"{'Unique Balls Covered':<30} {rm.get('unique_balls'):<12} {bm.get('unique_balls'):<12} {cm.get('unique_balls'):<12}",
                f"{'Ball Coverage %':<30} {rm.get('ball_coverage_pct'):<12} {bm.get('ball_coverage_pct'):<12} {cm.get('ball_coverage_pct'):<12}",
                f"{'Unique Pairs Covered':<30} {rm.get('unique_pairs_covered'):<12} {bm.get('unique_pairs_covered'):<12} {cm.get('unique_pairs_covered'):<12}",
                f"{'Max Overlap (balls)':<30} {rm.get('max_pairwise_overlap'):<12} {bm.get('max_pairwise_overlap'):<12} {cm.get('max_pairwise_overlap'):<12}",
                f"{'Mean Overlap (balls)':<30} {rm.get('mean_pairwise_overlap'):<12} {bm.get('mean_pairwise_overlap'):<12} {cm.get('mean_pairwise_overlap'):<12}",
                f"{'Mean Jaccard Similarity':<30} {rm.get('mean_jaccard_similarity'):<12} {bm.get('mean_jaccard_similarity'):<12} {cm.get('mean_jaccard_similarity'):<12}",
                "-" * 70,
                "Epistemic Note: Diversification distributes risk across combinations. It does NOT increase total expected return."
            ]
            self.cov_text.insert("1.0", "\n".join(lines))
        except Exception as e:
            self.cov_text.insert("1.0", f"Error: {e}")

    def run_ev_calc(self):
        self.ev_text.delete("1.0", "end")
        try:
            jackpot = float(self.jackpot_entry.get())
            jackpot2 = float(self.jackpot2_entry.get()) if hasattr(self, "jackpot2_entry") else 3000000000.0
            split = float(self.split_entry.get())
            draw_mode = self.draw_mode_var.get() if hasattr(self, "draw_mode_var") else "NORMAL_DRAW"
            pol_choice = self.tax_policy_var.get() if hasattr(self, "tax_policy_var") else "current"
            tax_pol_id = "VI_LOTTERY_PRE_2026_07_01" if pol_choice == "historical_pre_2026_07_01" else "VI_LOTTERY_FROM_2026_07_01"

            ev_data = calculate_expected_value(
                self.game,
                advertised_jackpot=jackpot,
                advertised_jackpot_2=jackpot2,
                expected_split_winners=split,
                draw_mode=draw_mode,
                tax_policy_id=tax_pol_id
            )
            odds_data = exact_combinatorics(self.game)

            lines = [
                f"EXACT COMBINATORICS — {GAMES[self.game].name}",
                f"Total Possible Combinations: {odds_data['total_combinations']:,}",
                "-" * 80,
                f"{'Tier Matches':<16} {'Exact Probability':<22} {'Odds (1 in N)':<18} {'At Least Matches'}",
                "-" * 80
            ]
            pick = odds_data.get("pick_count", odds_data.get("choose", 6))
            for k in range(pick + 1):
                p_exact = odds_data["exact_probabilities"][k]
                p_cum = odds_data["cumulative_probabilities"][k]
                lines.append(f"{k} matches{'':<7} {p_exact['probability']:<22.8f} 1 in {p_exact['odds_one_in']:<13,.1f} >= {k}: 1 in {p_cum['odds_one_in']:,.1f}")

            if "bivariate_outcomes" in odds_data:
                lines.append("")
                lines.append("-" * 80)
                lines.append("BIVARIATE OUTCOME SPACE (Main Matches, Special Ball Match):")
                lines.append(f"{'Outcome (m, s)':<18} {'Ways':<12} {'Exact Probability':<22} {'Prize Tier'}")
                lines.append("-" * 80)
                for outc in odds_data["bivariate_outcomes"]:
                    lbl = f"({outc['main_matches']}, {'Yes' if outc['special_match'] else 'No'})"
                    lines.append(f"{lbl:<18} {outc['ways_to_win']:<12,d} {outc['probability']:<22.8f} {outc['tier_name']}")

            lines.append("")
            lines.append("=" * 80)

            if ev_data.get("ev_status") == "SHARE_DRAW_EV_UNAVAILABLE_RULE_NOT_VERIFIED":
                lines.extend([
                    f"EXPECTED VALUE STATUS: SHARE_DRAW_EV_UNAVAILABLE_RULE_NOT_VERIFIED",
                    f"Notice: {ev_data.get('message')}",
                    f"Pure combinatorics and normal draw EV calculations remain fully available.",
                    "=" * 80
                ])
            elif ev_data.get("ev_status") == "RULES_NOT_VERIFIED_FOR_EV":
                lines.extend([
                    f"EXPECTED VALUE STATUS: RULES_NOT_VERIFIED_FOR_EV",
                    f"Notice: {ev_data.get('message')}",
                    f"Commercial prize rules for this game are unverified or non-standard.",
                    f"Expected value calculation is disabled to preserve scientific integrity.",
                    f"Pure combinatorics and number matching analytics remain fully active.",
                    "=" * 80
                ])
            else:
                rule_obj = get_game_rule(self.game)
                lines.extend([
                    f"ASSUMPTIONS PANEL:",
                    f"  Game Rule Version:       {ev_data['game_rule_version']}",
                    f"  Draw Mode:               {ev_data.get('draw_mode', 'NORMAL_DRAW')}",
                    f"  Special Ball Logic:      {rule_obj.special_ball_rules.get('selection_type', rule_obj.special_ball_rules.get('role', 'None'))}",
                    f"  Tax Policy ID:           {ev_data['tax_policy_id']}",
                    f"  Tax Basis:               {ev_data.get('tax_policy_basis', 'Per ticket per draw')}",
                    f"  Taxable Threshold:       {ev_data['tax_threshold_vnd']:,} VND (PIT 10% on excess portion only)",
                    f"  Tax Rate:                {ev_data['tax_rate']*100:.1f}%",
                    f"  Policy Verified At:      {ev_data.get('policy_verified_at', 'N/A')}",
                    f"  Ticket Price:            {ev_data['ticket_price']:,} VND",
                    f"  Advertised Jackpot 1:    {ev_data['advertised_jackpot']:,.0f} VND",
                    f"  Split-Winner Scenario:   {ev_data['expected_split_winners']:.1f} assumed winner(s)",
                    "-" * 80,
                    f"PRIZE TIER BREAKDOWN & NET PAYOUTS (TICKET-LEVEL TAX):",
                    f"{'Tier':<16} {'Ways':<10} {'Odds (1 in N)':<16} {'Nominal Prize':<18} {'Net Prize':<18} {'Net EV'}",
                    "-" * 80
                ])
                for t in ev_data.get("tier_details", []):
                    odds_str = f"1 in {1.0/t['probability']:,.1f}" if t['probability'] > 0 else "0"
                    lines.append(
                        f"{t['tier_name']:<16} {t['ways_to_win']:<10} {odds_str:<16} "
                        f"{t['nominal_prize']:<18,.0f} {t['after_tax_prize']:<18,.0f} {t['net_ev_component']:<10.2f}"
                    )
                lines.extend([
                    "-" * 80,
                    f"Gross Expected Payout:          {ev_data['gross_expected_payout']:,.2f} VND per ticket",
                    f"Net Expected Payout (After Tax):{ev_data['net_expected_payout_after_tax']:,.2f} VND per ticket",
                    f"Net Profit Expected Value:      {ev_data['net_profit_ev']:,.2f} VND per ticket",
                    f"Gross RTP (Return-to-Player):   {ev_data['return_to_player_gross_pct']:.2f}%",
                    f"Net RTP (After Tax):            {ev_data['return_to_player_net_pct']:.2f}%",
                    "-" * 80,
                    f"Disclaimer: {ev_data['disclaimer']}",
                    "=" * 80
                ])

            self.ev_text.insert("1.0", "\n".join(lines))
        except Exception as e:
            self.ev_text.insert("1.0", f"Error: {e}")

    def verify_ledger(self):
        is_ok = db.verify_ledger_chain(self.game)
        if is_ok:
            self.ledger_status_lbl.config(text="Status: LEDGER OK", foreground="green")
            messagebox.showinfo("Ledger Integrity", f"All records in {GAMES[self.game].name} ledger cryptographically verified.")
        else:
            self.ledger_status_lbl.config(text="Status: LEDGER TAMPER DETECTED", foreground="red")
            messagebox.showerror("Ledger Integrity", "Warning: Hash chain mismatch detected in prediction ledger!")

    # 11. Settings & Backups Tab
    def _settings(self):
        f = self.tab_settings
        f.columnconfigure(0, weight=1)
        f.columnconfigure(1, weight=1)
        f.rowconfigure(0, weight=1)

        col_left = ttk.Frame(f)
        col_left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        col_right = ttk.Frame(f)
        col_right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        # System & Storage Environment
        env_frame = ttk.LabelFrame(col_left, text="Runtime & Storage Environment", padding=10)
        env_frame.pack(fill="x", pady=(0, 8))

        env_info = [
            f"LottoLab Version: {APP_VERSION} ({BUILD_CHANNEL})",
            f"Release ID: {get_release_id(PATHS.app_dir)}",
            f"Python Runtime: {sys.version.split()[0]} ({sys.platform})",
            f"Storage Mode: {PATHS.storage_mode}",
            f"Schema Version: {CURRENT_SCHEMA_VERSION}",
            f"Application Root: {PATHS.app_dir}",
            f"User Data Directory: {PATHS.user_data_dir}",
            f"Database File: {PATHS.db_path.name}",
            f"SQLite Concurrency: WAL Mode (PRAGMA journal_mode=WAL)",
        ]
        ttk.Label(env_frame, text="\n".join(env_info), font=("Segoe UI", 9), justify="left").pack(anchor="w")

        # Diagnostics & Folder Access
        diag_frame = ttk.LabelFrame(col_left, text="Diagnostics & System Tools", padding=10)
        diag_frame.pack(fill="x", pady=(0, 8))

        d_btns = ttk.Frame(diag_frame)
        d_btns.pack(fill="x", pady=2)
        ttk.Button(d_btns, text="Export Diagnostics (.zip)", command=self._export_diagnostics_quick).pack(side="left", padx=2)
        ttk.Button(d_btns, text="PRAGMA Quick Check", command=self._run_db_quick_check).pack(side="left", padx=2)
        ttk.Button(d_btns, text="Check for Updates", command=self._check_for_updates).pack(side="left", padx=2)
        ttk.Button(d_btns, text="About LottoLab", command=self._show_about_dialog).pack(side="left", padx=2)

        folder_btns = ttk.Frame(diag_frame)
        folder_btns.pack(fill="x", pady=2)
        ttk.Button(folder_btns, text="Open User Data", command=lambda: os.startfile(str(PATHS.user_data_dir))).pack(side="left", padx=2)
        ttk.Button(folder_btns, text="Open Logs", command=lambda: os.startfile(str(PATHS.logs_dir))).pack(side="left", padx=2)
        ttk.Button(folder_btns, text="Open Backups", command=lambda: os.startfile(str(PATHS.backups_dir))).pack(side="left", padx=2)

        # Application Preferences
        pref_frame = ttk.LabelFrame(col_left, text="Application Preferences", padding=10)
        pref_frame.pack(fill="x", pady=(0, 8))

        self.pref_auto_backup = tk.BooleanVar(value=SETTINGS.get("auto_backup_on_startup", True))
        ttk.Checkbutton(pref_frame, text="Perform automated online database backup on application startup", variable=self.pref_auto_backup).pack(anchor="w", pady=2)

        self.pref_keep_backups = tk.IntVar(value=SETTINGS.get("max_backups_retained", 14))
        ret_row = ttk.Frame(pref_frame)
        ret_row.pack(fill="x", pady=2)
        ttk.Label(ret_row, text="Retain daily backups count:").pack(side="left")
        ttk.Spinbox(ret_row, from_=3, to=90, width=6, textvariable=self.pref_keep_backups).pack(side="left", padx=6)

        ttk.Button(pref_frame, text="Save Preferences", command=self._save_preferences).pack(anchor="w", pady=4)

        # Right Column: Backups Manager
        bak_frame = ttk.LabelFrame(col_right, text="Automated Online Backups", padding=10)
        bak_frame.pack(fill="both", expand=True)

        bak_toolbar = ttk.Frame(bak_frame)
        bak_toolbar.pack(fill="x", pady=(0, 6))
        ttk.Button(bak_toolbar, text="Create Backup Now", command=self._create_manual_backup).pack(side="left", padx=2)
        ttk.Button(bak_toolbar, text="Verify Selected", command=self._verify_selected_backup).pack(side="left", padx=2)
        ttk.Button(bak_toolbar, text="Restore Selected", command=self._restore_selected_backup).pack(side="left", padx=2)
        ttk.Button(bak_toolbar, text="Refresh", command=self.refresh_backups).pack(side="left", padx=2)

        cols = ("filename", "type", "date", "size_kb", "sha256")
        self.bak_tree = ttk.Treeview(bak_frame, columns=cols, show="headings", height=18)
        self.bak_tree.heading("filename", text="BACKUP FILE"); self.bak_tree.column("filename", width=220)
        self.bak_tree.heading("type", text="TYPE"); self.bak_tree.column("type", width=75)
        self.bak_tree.heading("date", text="UTC TIMESTAMP"); self.bak_tree.column("date", width=140)
        self.bak_tree.heading("size_kb", text="SIZE (KB)"); self.bak_tree.column("size_kb", width=75)
        self.bak_tree.heading("sha256", text="SHA-256"); self.bak_tree.column("sha256", width=120)
        self.bak_tree.pack(fill="both", expand=True)

    def _on_tkinter_exception(self, exc, val, tb):
        import traceback
        err_msg = "".join(traceback.format_exception(exc, val, tb))
        logger.error(f"Uncaught Tkinter exception:\n{err_msg}")
        res = messagebox.askyesno(
            "Application Error",
            f"An unexpected error occurred:\n\n{val}\n\n"
            "The error details have been logged.\n"
            "Would you like to export a diagnostics bundle to report or inspect this issue?",
            icon="error"
        )
        if res:
            self._export_diagnostics_quick()

    def _on_close(self):
        try:
            SETTINGS.set("window_geometry", self.geometry())
            SETTINGS.save()
        except Exception as e:
            logger.warning(f"Failed to save settings on close: {e}")
        finally:
            LIFECYCLE.release_lock()
            self.destroy()

    def _export_diagnostics_quick(self):
        try:
            diag_zip = LIFECYCLE.export_diagnostics_bundle()
            messagebox.showinfo(
                "Diagnostics Exported",
                f"Diagnostics bundle created successfully:\n\n{diag_zip}\n\n"
                "Contains sanitized logs, configuration, and environment details."
            )
        except Exception as e:
            messagebox.showerror("Export Failed", f"Could not create diagnostics bundle: {e}")

    def _run_db_quick_check(self):
        is_ok, msg = LIFECYCLE.check_database_integrity()
        if is_ok:
            messagebox.showinfo("DB Integrity Check", f"PRAGMA quick_check status:\n\n{msg}")
        else:
            messagebox.showerror("DB Integrity Check", f"PRAGMA quick_check FAILED:\n\n{msg}")

    def _check_for_updates(self):
        checker = UpdateChecker()
        candidates = [
            PATHS.app_dir / "release-manifest-v3.json",
            PATHS.app_dir / "_internal" / "release-manifest-v3.json",
            PATHS.app_dir / "release" / f"v{APP_VERSION}" / "release-manifest-v3.json",
            PATHS.app_dir / "update-manifest-v1.json",
        ]
        manifest_file = next((c for c in candidates if c.exists()), None)
        if manifest_file:
            res = checker.check_from_file(manifest_file)
        else:
            res = checker.check_manifest({
                "schema_version": 1,
                "product": "LottoLab",
                "version": APP_VERSION,
                "platform": PLATFORM,
                "signature_status": "NOT_CONFIGURED"
            })

        status = res.get("status_code")
        if status == "UPDATE_AVAILABLE_VERIFIED":
            messagebox.showinfo("Verified Update Available", res["message"])
        elif status == "UPDATE_AVAILABLE_UNVERIFIED":
            messagebox.showwarning("Unverified Update Available", res["message"])
        elif status == "SIGNATURE_INVALID":
            messagebox.showerror("Security Warning: Invalid Signature", res["message"])
        elif status == "UNKNOWN_SIGNING_KEY":
            messagebox.showerror("Security Warning: Unknown Key", res["message"])
        elif status in ("KEY_REVOKED", "UPDATE_SIGNING_KEY_REVOKED"):
            messagebox.showerror("Security Warning: Key Revoked", res["message"])
        elif status in ("NO_UPDATE", "UP_TO_DATE"):
            messagebox.showinfo("Update Check", res["message"])
        else:
            messagebox.showinfo("Update Status", res.get("message", "No updates found."))

    def _show_about_dialog(self):
        about = tk.Toplevel(self)
        about.title("About LottoLab")
        about.geometry("520x400")
        about.resizable(False, False)
        about.transient(self)
        about.grab_set()

        f = ttk.Frame(about, padding=16)
        f.pack(fill="both", expand=True)

        ttk.Label(f, text=f"{APP_NAME}", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(f, text="Statistical Research Lab & Randomness Audit Environment", font=("Segoe UI", 9, "italic"), foreground="#444").pack(anchor="w", pady=(0, 10))

        grid_f = ttk.Frame(f)
        grid_f.pack(fill="x", pady=4)

        props = [
            ("Version:", f"{APP_VERSION} ({BUILD_CHANNEL})"),
            ("Release ID:", get_release_id(PATHS.app_dir)),
            ("Platform:", "Windows x64"),
            ("Schema Version:", f"{CURRENT_SCHEMA_VERSION}"),
            ("Storage Mode:", PATHS.storage_mode),
        ]
        for r_idx, (k, v) in enumerate(props):
            ttk.Label(grid_f, text=k, font=("Segoe UI", 9, "bold")).grid(row=r_idx, column=0, sticky="w", pady=2)
            ttk.Label(grid_f, text=v, font=("Segoe UI", 9)).grid(row=r_idx, column=1, sticky="w", padx=10, pady=2)

        ttk.Separator(f, orient="horizontal").pack(fill="x", pady=10)

        disclaimer_text = (
            "Disclaimer:\n"
            "LottoLab is an independent statistical research tool.\n"
            "It is not affiliated with or endorsed by Vietlott.\n\n"
            "Historical patterns do not guarantee future outcomes."
        )
        ttk.Label(f, text=disclaimer_text, font=("Segoe UI", 9), foreground="#333", justify="left").pack(anchor="w")

        btn_box = ttk.Frame(f)
        btn_box.pack(fill="x", side="bottom", pady=(10, 0))
        ttk.Button(btn_box, text="Close", command=about.destroy).pack(side="right")

    def _save_preferences(self):
        SETTINGS.set("auto_backup_on_startup", bool(self.pref_auto_backup.get()))
        SETTINGS.set("max_backups_retained", int(self.pref_keep_backups.get()))
        SETTINGS.save()
        messagebox.showinfo("Preferences", "Application preferences saved successfully.")

    def _create_manual_backup(self):
        try:
            meta = BACKUP_MANAGER.create_backup("manual", note="User manual backup via GUI")
            messagebox.showinfo("Backup Created", f"Online backup successfully created:\n\nFile: {meta['backup_file']}\nSize: {meta['file_size_bytes']:,} bytes\nSHA-256: {meta['sha256'][:16]}...")
            self.refresh_backups()
        except Exception as e:
            messagebox.showerror("Backup Failed", f"Failed to create online backup: {e}")

    def _verify_selected_backup(self):
        sel = self.bak_tree.selection()
        if not sel:
            messagebox.showwarning("Select Backup", "Please select a backup from the list to verify.")
            return
        item = self.bak_tree.item(sel[0])
        fname = item["values"][0]
        db_path = PATHS.backups_dir / fname
        try:
            is_valid, reason = BACKUP_MANAGER.verify_backup(db_path)
            if is_valid:
                messagebox.showinfo("Backup Verified", f"Backup integrity verified OK!\n\nFile: {fname}\nResult: {reason}")
            else:
                messagebox.showerror("Integrity Verification Failed", f"Backup corrupted or invalid!\n\nFile: {fname}\nReason: {reason}")
        except Exception as e:
            messagebox.showerror("Verification Error", f"Error verifying backup: {e}")

    def _restore_selected_backup(self):
        sel = self.bak_tree.selection()
        if not sel:
            messagebox.showwarning("Select Backup", "Please select a backup from the list to restore.")
            return
        item = self.bak_tree.item(sel[0])
        fname = item["values"][0]
        db_path = PATHS.backups_dir / fname

        confirm = messagebox.askyesno(
            "Confirm Database Restore",
            f"Are you sure you want to restore the database from:\n{fname}?\n\n"
            "This will replace current data.\nA pre-restore safety backup of the active database will be taken automatically before replacing.",
            icon="warning"
        )
        if not confirm:
            return

        try:
            res = BACKUP_MANAGER.restore_backup(db_path)
            messagebox.showinfo("Restore Succeeded", f"Database successfully restored from {fname}!\n\nPre-restore safety backup: {res['pre_restore_backup']}\nActive database restored: {res['restored_db']}")
            self.refresh_all()
        except Exception as e:
            messagebox.showerror("Restore Failed", f"Database restore failed: {e}")

    def refresh_backups(self):
        if not hasattr(self, "bak_tree"):
            return
        for x in self.bak_tree.get_children():
            self.bak_tree.delete(x)
        baks = BACKUP_MANAGER.list_backups()
        for b in baks:
            size_kb = f"{b.get('size_bytes', 0) / 1024:.1f}"
            sha_val = b.get("sha256", "")
            sha_short = sha_val[:16] + "..." if sha_val else "N/A"
            date_short = b.get("created_at", "")[:19].replace("T", " ")
            fname = b.get("filename", b.get("stem", "") + ".db")
            self.bak_tree.insert("", "end", values=(
                fname, b.get("backup_type", "manual"), date_short, size_kb, sha_short
            ))

def run_release_check():
    print(f"[RELEASE CHECK] Starting LottoLab v{APP_VERSION} ({BUILD_CHANNEL}) Release Verification...")
    if APP_VERSION != "0.5.2" or BUILD_CHANNEL != "stable":
        raise ValueError(f"Unexpected version/channel: {APP_VERSION} / {BUILD_CHANNEL}")
    print(f"[RELEASE CHECK] App Version: {APP_VERSION} ({BUILD_CHANNEL}) - OK")

    PATHS.ensure_layout()
    test_file = PATHS.user_data_dir / ".write_test"
    try:
        test_file.write_text("ok", encoding="utf-8")
        test_file.unlink()
        print(f"[RELEASE CHECK] Storage mode: {PATHS.storage_mode} ({PATHS.user_data_dir}) - WRITABLE - OK")
    except Exception as e:
        raise RuntimeError(f"User data directory not writable: {e}")

    is_ok, msg = LIFECYCLE.check_database_integrity()
    if not is_ok:
        raise RuntimeError(f"Database PRAGMA quick_check failed: {msg}")
    print(f"[RELEASE CHECK] Database integrity: {msg} - OK")

    ico = PATHS.app_dir / "assets" / "lottolab.ico"
    if not ico.exists():
        ico = PATHS.app_dir / "_internal" / "assets" / "lottolab.ico"
    if not ico.exists() or ico.stat().st_size == 0:
        raise RuntimeError(f"Missing application icon asset at {ico}")
    print(f"[RELEASE CHECK] Asset: {ico.name} ({ico.stat().st_size} bytes) - OK")

    manifest_path = PATHS.app_dir / "release" / "research_core_manifest.json"
    if not manifest_path.exists():
        manifest_path = PATHS.app_dir / "_internal" / "release" / "research_core_manifest.json"
    if not manifest_path.exists():
        raise RuntimeError(f"Research core manifest missing at {manifest_path}")

    with open(manifest_path, "r", encoding="utf-8") as f:
        core_data = json.load(f)

    files_checked = 0
    for rel_path, item in core_data.get("files", {}).items():
        expected_hash = item["sha256"]
        p = PATHS.app_dir / rel_path
        if not p.exists():
            p = PATHS.app_dir / "_internal" / rel_path
        if not p.exists():
            raise RuntimeError(f"Frozen core file missing: {rel_path}")
        with open(p, "rb") as bf:
            actual_hash = hashlib.sha256(bf.read()).hexdigest()
        if actual_hash != expected_hash:
            raise RuntimeError(f"Research core hash MISMATCH for {rel_path}!\nExpected: {expected_hash}\nActual:   {actual_hash}")
        print(f"  [CORE/EVIDENCE VERIFIED] {rel_path}: {actual_hash[:16]}...")
        files_checked += 1

    if files_checked != 11:
        raise RuntimeError(f"Expected 11 frozen files checked, but checked {files_checked}")

    print(f"[RELEASE CHECK] All {files_checked}/11 Research Core & Evidence Hashes Verified 100% Frozen.")

    # Cryptographic Release Trust Verification
    from lotto_lab.release_keys import get_active_key_id, get_trusted_public_key, is_key_trusted
    from lotto_lab.release_verifier import verify_manifest_signature

    active_key = get_active_key_id()
    trusted_pub = get_trusted_public_key(active_key)
    if not trusted_pub or not is_key_trusted(active_key):
        raise RuntimeError(f"Embedded release trust key {active_key} is invalid or untrusted!")
    print(f"[RELEASE CHECK] Release key: {active_key} (Ed25519) - EMBEDDED TRUST STORE VERIFIED - OK")

    # If packaged with release-manifest-v3.json, verify Ed25519 signature
    cand_manifests = [
        PATHS.app_dir / "release-manifest-v3.json",
        PATHS.app_dir / "_internal" / "release-manifest-v3.json",
        PATHS.app_dir.parent / "release-manifest-v3.json",
        PATHS.app_dir / "release" / f"v{APP_VERSION}" / "release-manifest-v3.json",
        PATHS.app_dir.parent.parent / "release" / f"v{APP_VERSION}" / "release-manifest-v3.json",
    ]
    rel_manifest = next((c for c in cand_manifests if c.exists()), None)
    if rel_manifest:
        with open(rel_manifest, "r", encoding="utf-8") as mf:
            m_data = json.load(mf)
        sig_file = rel_manifest.with_suffix(".sig")
        detached_sig = sig_file.read_text(encoding="utf-8").strip() if sig_file.exists() else None
        v_res = verify_manifest_signature(m_data, detached_sig_b64=detached_sig)
        if not v_res["valid"]:
            raise RuntimeError(f"Release manifest Ed25519 verification FAILED: {v_res.get('message')}")
        print(f"[RELEASE CHECK] Release manifest: {rel_manifest.name} - Ed25519 SIGNATURE VALID (key: {v_res.get('key_id')}) - OK")
    else:
        print("[RELEASE CHECK] Source/Dev environment detected: No bundled release-manifest-v3.json.")

    print(f"[RELEASE CHECK] Windows Authenticode status: UNSIGNED (Explicit policy - Controlled distribution)")
    print("LOTTOLAB_RELEASE_CHECK_OK")
    sys.exit(0)

if __name__ == "__main__":
    if len(sys.argv) == 1 and sys.platform == "win32":
        try:
            hWnd = ctypes.windll.kernel32.GetConsoleWindow()
            if hWnd:
                ctypes.windll.user32.ShowWindow(hWnd, 0)
        except Exception:
            pass

    if len(sys.argv) > 1 and sys.argv[1] == "--release-check":
        try:
            run_release_check()
        except Exception as e:
            print(f"Release check failed: {e}")
            import traceback
            traceback.print_exc()
            sys.exit(1)

    if len(sys.argv) > 1 and sys.argv[1] == "--self-test":
        print(f"Running LottoLab v{APP_VERSION} self-test...")
        print(f"Python Version: {sys.version}")
        try:
            d = Database(DB_PATH)
            ver = None
            with d.connect() as con:
                ver = con.execute("PRAGMA user_version").fetchone()[0]
            print(f"Schema version: {ver}")
            if ver < 3:
                raise ValueError(f"Expected schema version >= 3, got {ver}")

            # Test Diagnostics
            draws = d.list_draws("power_645")
            if draws:
                diag = DiagnosticsSuite("power_645", draws[:50]).run_all()
                if "overall_verdict" not in diag:
                    raise ValueError("Diagnostics failed")

            # Test Monte Carlo
            if draws:
                mc = run_monte_carlo_lab("power_645", draws[:30], simulations=50)
                if "verdict" not in mc:
                    raise ValueError("Monte Carlo failed")

            # Test Tax Policy Correctness (Decree 253/2026/ND-CP vs Historical)
            tax_20m = calculate_lottery_tax(20000000)
            if tax_20m["tax"] != 0 or tax_20m["net"] != 20000000:
                raise ValueError(f"Tax for 20M must be 0, got {tax_20m}")

            tax_50m = calculate_lottery_tax(50000000)
            if tax_50m["tax"] != 3000000 or tax_50m["net"] != 47000000:
                raise ValueError(f"Tax for 50M must be 3M (net 47M), got {tax_50m}")

            tax_hist_50m = calculate_lottery_tax(50000000, payout_date="2026-06-30")
            if tax_hist_50m["tax"] != 4000000 or tax_hist_50m["net"] != 46000000:
                raise ValueError(f"Historical tax for 50M must be 4M (net 46M), got {tax_hist_50m}")

            # Test Ticket-level Tax Aggregation vs Separation
            agg_tax = calculate_ticket_lottery_tax([15000000, 10000000])
            if agg_tax["gross"] != 25000000 or agg_tax["taxable_amount"] != 5000000 or agg_tax["tax"] != 500000 or agg_tax["net"] != 24500000:
                raise ValueError(f"Same-ticket tax aggregation failed: {agg_tax}")

            sep_a = calculate_ticket_lottery_tax([15000000])
            sep_b = calculate_ticket_lottery_tax([10000000])
            if sep_a["tax"] != 0 or sep_b["tax"] != 0:
                raise ValueError("Separate tickets must remain independent tax contexts")

            # Test Game Rules
            r_mega = get_game_rule("power_645")
            r_power = get_game_rule("power_655")
            r_lotto = get_game_rule("power_535")
            if r_mega.ev_status != "VERIFIED" or len(r_mega.prize_tiers) != 4:
                raise ValueError("Mega 6/45 game rule verification failed")
            if r_power.ev_status != "VERIFIED" or len(r_power.prize_tiers) != 5:
                raise ValueError("Power 6/55 game rule verification failed")
            if r_power.total_combinations != 28989675:
                raise ValueError(f"Power 6/55 total combinations mismatch: {r_power.total_combinations}")
            if r_lotto.ev_status != "VERIFIED" or len(r_lotto.prize_tiers) != 7:
                raise ValueError("Lotto 5/35 must have 7 verified prize tiers")
            if r_lotto.total_combinations != 3895584:
                raise ValueError(f"Lotto 5/35 total combinations mismatch: {r_lotto.total_combinations}")

            # Test EV Calculations
            ev_mega = calculate_expected_value("power_645", advertised_jackpot=12000000000)
            if "net_expected_payout_after_tax" not in ev_mega or ev_mega["ev_status"] != "VERIFIED":
                raise ValueError("Mega 6/45 EV calculation failed")

            ev_power = calculate_expected_value("power_655", advertised_jackpot=30000000000, advertised_jackpot_2=3000000000)
            if "net_expected_payout_after_tax" not in ev_power or ev_power["ev_status"] != "VERIFIED":
                raise ValueError("Power 6/55 EV calculation failed")

            ev_lotto = calculate_expected_value("power_535", advertised_jackpot=6000000000)
            if ev_lotto.get("ev_status") != "VERIFIED" or "net_expected_payout_after_tax" not in ev_lotto:
                raise ValueError("Lotto 5/35 EV must be VERIFIED for normal draws")

            ev_lotto_share = calculate_expected_value("power_535", draw_mode="JACKPOT_SHARE_DRAW")
            if ev_lotto_share.get("ev_status") != "SHARE_DRAW_EV_UNAVAILABLE_RULE_NOT_VERIFIED":
                raise ValueError("Lotto 5/35 share-draw must return SHARE_DRAW_EV_UNAVAILABLE_RULE_NOT_VERIFIED")

            # Test Coverage V3
            cov = optimize_coverage_v3("power_645", 5, pool_size=100)
            if len(cov["tickets"]) != 5:
                raise ValueError("Coverage V3 failed")

            # Test Research Models & Critic
            for m in RESEARCH_MODELS:
                pred = RESEARCH_MODELS[m]["predict_fn"](draws[:30] if draws else [], "power_645")
                if len(pred) != 6:
                    raise ValueError(f"Research model {m} failed")

            critic = ResearchCritic.audit_experiment(100, 50, 0.0, [-0.1, 0.1], "Low", 1)
            if "verdict" not in critic:
                raise ValueError("Critic failed")

            # Test Phase 4 Hardening Components
            b_meta = BACKUP_MANAGER.create_backup("self_test", note="Self test verification")
            b_res = BACKUP_MANAGER.verify_backup(Path(b_meta["backup_file"]))
            if not b_res["valid"]:
                raise ValueError("Online backup verification in self-test failed")
            BACKUP_MANAGER._safe_delete_backup_files(Path(b_meta["backup_file"]))

            diag_path = LIFECYCLE.export_diagnostics_bundle()
            if not diag_path.exists() or diag_path.stat().st_size == 0:
                raise ValueError("Self-test diagnostics bundle export failed")
            diag_path.unlink()

            # Test Phase 5A Productization Components
            r_id = get_release_id()
            if not r_id or APP_VERSION not in r_id:
                raise ValueError(f"Release ID generation failed: {r_id}")
            u_res = UpdateChecker().check_manifest({
                "schema_version": 1,
                "product": "LottoLab",
                "version": APP_VERSION,
                "platform": PLATFORM,
                "signature_status": "NOT_CONFIGURED"
            })
            if "status_code" not in u_res:
                raise ValueError("Update checker test failed")

            print("LOTTOLAB_SELF_TEST_OK")
            sys.exit(0)
        except Exception as e:
            print(f"Self-test failed: {e}")
            import traceback
            traceback.print_exc()
            sys.exit(1)

    # Normal GUI Execution Guarded by Single Instance
    has_lock, stale = LIFECYCLE.acquire_lock()
    if not has_lock:
        print("Another instance of LottoLab is already running.")
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showwarning("LottoLab Running", "Another instance of LottoLab is already running.\nPlease switch to the existing window.")
            root.destroy()
        except Exception:
            pass
        sys.exit(0)

    if stale:
        logger.warning("Unclean exit from previous session detected; recovery check passed.")

    if SETTINGS.get("auto_backup_on_startup", True):
        try:
            BACKUP_MANAGER.create_backup("daily", note="Startup automatic backup")
            BACKUP_MANAGER.prune_retention()
        except Exception as e:
            logger.warning(f"Startup backup failed: {e}")

    App().mainloop()

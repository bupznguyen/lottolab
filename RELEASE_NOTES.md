# LottoLab v0.4.0 Release Notes

**Build Version:** 0.4.0  
**Build Channel:** Stable  
**Target Platform:** Windows x64 (Windows 10 / 11)  
**Release Date:** October 2026  
**License:** Clean-room independent scientific research software  

---

## What's New in v0.4.0 (Windows Release Hardening)

LottoLab v0.4.0 transforms the statistical research lab into a production-grade, hardened Windows desktop application. It introduces robust data preservation, crash recovery, clean portability, and an integrated system management interface without touching any predictive or scientific models.

### 1. Standalone Portable Windows Build
- Packaged as a standalone one-directory distribution (`LottoLab.exe`) requiring zero pre-installed Python environments.
- High-DPI awareness enabled natively for crisp typography on 4K and multi-monitor setups.
- Official application icon and Windows version metadata embedded (`build/file_version_info.txt`).

### 2. Dual Storage Architecture (Installed vs. Portable Mode)
- **Installed Mode (Default):** Code and binaries reside in installation paths while research databases, logs, reports, and backups are strictly isolated in `%LOCALAPPDATA%\LottoLab`.
- **Portable Mode:** Creating a `portable.flag` file in the application directory immediately redirects all user research data to `<APP_DIR>\userdata`, allowing LottoLab to run from USB drives or isolated folders without writing to user profiles.

### 3. Automated SQLite Online Backup & Restore Manager
- Uses the SQLite Online Backup API (`conn.backup()`) to guarantee zero WAL corruption even during active database transactions.
- Automated checksum verification: Generates `.sha256` digest files and metadata JSON for every backup.
- Safe Restore Workflow: Automatically takes a pre-restore backup before any database restoration, with automated rollback in case of integrity check failure.
- Configurable retention policy (daily, pre-update, and pre-migration backups).

### 4. Crash Recovery & Single-Instance Guard
- Prevents concurrent process conflicts via `runtime.lock`.
- Stale lock detection on startup: Automatically detects crashed or terminated PIDs, verifies database health via `PRAGMA quick_check`, and resumes safely without manual lock file cleanup.
- Global Tkinter exception handler with one-click diagnostic reporting.

### 5. Diagnostics & Troubleshooting Package
- One-click export of sanitized diagnostic bundles (`LottoLab_Diagnostics_<timestamp>.zip`) containing environment details, log excerpts, and database integrity statistics with sensitive paths omitted.

### 6. Settings & Backups GUI Tab
- New dedicated tab in the application notebook providing runtime environment inspection, backup creation, verification, restore, and preference management.

### 7. Frozen Scientific Research Core
- **Zero changes** to research modules or Phase 2.1 evidence artifacts.
- Cryptographic verification manifest (`release/research_core_manifest.json`) guarantees that all 7 research modules and 4 holdout evidence files remain 100% frozen:
  - `lotto_lab/engine.py`: `1c71c2c4b1e8e2c2...`
  - `lotto_lab/research_models.py`: `f6af6c3e3b65ab4e...`
  - `lotto_lab/baseline.py`: `b88432abae609a14...`
  - `lotto_lab/nested_walk_forward.py`: `da013746195afe4c...`
  - `lotto_lab/diagnostics.py`: `bb2b5b393b66a10b...`
  - `lotto_lab/pattern_lab.py`: `363f090c79bc1c9f...`
  - `lotto_lab/research_critic.py`: `cb72f115d43457a1...`
  - `evaluation/model_freeze.json`: `858b7bc2f4bc7e94...`
  - `evaluation/evidence_results.json`: `dd3020f8e38d5cc6...`
  - `evaluation/evaluation_protocol.json`: `99507a557b7d610a...`
  - `evaluation/EVIDENCE_REPORT.md`: `3947e3c977ddcce8...`

---

## Verification & Self-Test CLI Commands
- `LottoLab.exe --self-test`: Executes 94 end-to-end tests across combinatorial, EV, tax policy, backup, and lifecycle modules (`LOTTOLAB_SELF_TEST_OK`).
- `LottoLab.exe --release-check`: Audits all 11 frozen files, user data directory permissions, assets, and database integrity (`LOTTOLAB_RELEASE_CHECK_OK`).

# LottoLab v0.5.0 — Quick Start Guide

Welcome to **LottoLab**, an independent statistical research lab and randomness audit desktop application for Windows x64.

---

## 1. Installation

### Option A: Professional Windows Installer (Recommended)
1. Download `LottoLab-Setup-v0.5.0-x64.exe`.
2. Run the setup wizard.
3. By default, LottoLab installs into:
   ```
   %LOCALAPPDATA%\Programs\LottoLab
   ```
4. A Start Menu shortcut `LottoLab` is created automatically.
5. You can optionally check the box to create a Desktop shortcut.

### Option B: Standalone Portable Mode (Zero Installation)
1. Download and extract `LottoLab-v0.5.0-win-x64.zip` to any folder or USB flash drive.
2. Inside the folder, rename `portable.flag.example` to `portable.flag`.
3. Launch `LottoLab.exe`.
4. All databases, backups, logs, and settings will remain strictly inside `.\userdata\` in the application folder.

---

## 2. Where is My Data Stored?

LottoLab completely isolates application binaries from user research data:

- **Installed Mode (Default):**
  ```
  %LOCALAPPDATA%\LottoLab\
  ├── data\lottolab.db          (SQLite research database)
  ├── backups\                  (Automated online backups)
  ├── logs\lottolab.log         (Application operational log)
  ├── reports\                  (Exported experiment reports)
  └── config\config.json        (User preferences)
  ```
- **Portable Mode:**
  Stored inside `<Application_Folder>\userdata\`.

---

## 3. Automated Online Database Backups

- Every time you open LottoLab, an automated snapshot is taken using the SQLite Online Backup API.
- You can create an on-demand backup at any time from the **Settings & Backups** tab (`Create Backup Now`).
- Every backup has a cryptographic `.sha256` digest and metadata record.
- In the **Settings & Backups** tab, you can select any backup and click `Verify Selected` to audit its integrity.

---

## 4. Safe Database Restore

To restore your database to an earlier point in time:
1. Open the **Settings & Backups** tab.
2. Select a valid backup from the list.
3. Click `Restore Selected`.
4. LottoLab will automatically take a safety snapshot of your current database (`pre_restore`) before restoring. If any error occurs, your active database is rolled back safely.

---

## 5. Offline Operation

LottoLab is **100% offline-capable**:
- Does not require an internet connection to run statistical tests, calculate expected values (EV), run Monte Carlo simulations, optimize coverage tickets, or audit the prediction ledger.
- You can sync new draw results from the community mirror or import historical draws from local CSV/JSONL files.

---

## 6. Checking for Updates

- Open the **Settings & Backups** tab.
- Click `Check for Updates`.
- LottoLab performs a manual metadata check without silent background downloads.
- If a new version is detected, manual download instructions and verification digests are presented.

---

## 7. Uninstallation & Data Preservation Invariant

When you uninstall LottoLab via Windows Settings / Add or Remove Programs:

- **Binaries and shortcuts are cleanly removed.**
- **User research data is PRESERVED by default.**
- Your database, historical draws, prediction ledger, forward observations, and backups in `%LOCALAPPDATA%\LottoLab` remain completely untouched.
- If you reinstall LottoLab in the future, all your historical research resumes seamlessly.

---

## 8. Epistemic Disclaimer & Scientific Notice

> [!IMPORTANT]
> - **LottoLab is an independent statistical research tool.** It is **not** affiliated with, authorized by, or endorsed by Vietlott or any lottery operator.
> - Lottery draws are designed as independent, identically distributed (IID) pseudo-random trials.
> - Historical frequencies, gaps, hot/cold heuristics, or statistical patterns **do not** guarantee future predictive advantage or financial return.
> - LottoLab is intended strictly for mathematical inquiry, education, and auditing randomness.

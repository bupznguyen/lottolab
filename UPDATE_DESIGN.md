# LottoLab Secure Update Pipeline Design

## 1. Executive Summary

This document specifies the architecture for reliable, safe, and verifiable application updates for LottoLab Windows.
Because LottoLab manages cryptographically linked prediction ledgers and empirical research registries, the update pipeline provides **verified pre-update backups**, **transactionally safe migration checks**, and **atomic binary replacement with rollback capability**.

---

## 2. Architectural Principles

1. **User Data Isolation:** Application binaries (`app_dir`) remain strictly isolated from user research artifacts (`user_data_dir`). An update replaces binaries without modifying or overwriting user databases, logs, reports, or backups.
2. **Mandatory Pre-Update Safety Backup:** No binary replacement or schema migration proceeds without taking an automated verified SQLite online backup (`pre_update` category) with SHA-256 validation.
3. **Cryptographic Release Verification:** All release packages are signed or accompanied by canonical SHA-256 manifests. Updates with mismatched hashes or truncated downloads are rejected before execution.
4. **Atomic Swap & Rollback:** Binary extraction occurs in an isolated staging folder. Binaries are swapped atomically. In case of verification failure, the prior version and database state are restored instantly.
5. **Clean Room & Privacy Invariant:** Telemetry, remote code execution, and unverified third-party binaries are strictly prohibited.

---

## 3. Update Lifecycle Flowchart

```mermaid
flowchart TD
    A["Check Remote Update Manifest"] --> B{"New Version Available?"}
    B -- No --> C["Current version is up to date"]
    B -- Yes --> D["Download Update Package (.zip + .sha256)"]
    D --> E{"Verify SHA-256 Checksum"}
    E -- Mismatch --> F["Abort: Corrupted / Tampered Download"]
    E -- Match --> G["Trigger Mandatory Pre-Update SQLite Backup"]
    G --> H{"Backup Verified OK?"}
    H -- No --> I["Abort: Safety Backup Failed"]
    H -- Yes --> J["Extract Binaries to Staging Folder"]
    J --> K["Execute Background Updater Helper"]
    K --> L["Shutdown Main Process & Release Locks"]
    L --> M["Atomic Rename / Replace App Directory"]
    M --> N["Launch New Binary with --release-check"]
    N --> O{"Release Check Passed?"}
    O -- Yes --> P["Update Succeeded: Clean Staging & Restart"]
    O -- No --> Q["Rollback Binaries & Restore Pre-Update Database"]
```

---

## 4. Manifest Schema (`release-manifest.json`)

The remote or local mirror hosts a version manifest:

```json
{
  "app_name": "LottoLab",
  "latest_version": "0.4.0",
  "min_supported_version": "0.1.0",
  "channel": "stable",
  "published_at_utc": "2026-10-08T05:57:00Z",
  "release_url": "https://mirror.lottolab.local/releases/v0.4.0/LottoLab-v0.4.0-win-x64.zip",
  "archive_name": "LottoLab-v0.4.0-win-x64.zip",
  "archive_sha256": "abcdef...",
  "size_bytes": 15420300,
  "schema_version": 3,
  "changelog_url": "https://mirror.lottolab.local/releases/v0.4.0/RELEASE_NOTES.md",
  "breaking_changes": false
}
```

---

## 5. Migration & Rollback Protocol

### 5.1 Pre-Update Backup
Prior to terminating the active instance:
- `BACKUP_MANAGER.create_backup("pre_update", note="Automated pre-update snapshot")`
- Validates hash and PRAGMA integrity on the backup copy.
- Retains up to 5 historical `pre_update` archives.

### 5.2 Standalone Update Helper (`updater.exe` / `update.bat`)
Because running executables cannot overwrite themselves on Windows (NTFS file locking):
1. The main process unpacks the staged update to `%LOCALAPPDATA%\LottoLab\cache\staging`.
2. The main process invokes `updater.exe --target <APP_DIR> --source <STAGING_DIR> --pid <CURRENT_PID>`.
3. The main process terminates gracefully, releasing `runtime.lock` and file handles.
4. `updater.exe` waits for the parent PID to terminate, then atomically swaps binaries:
   - Moves current directory to `<APP_DIR>.old`
   - Moves `<STAGING_DIR>` to `<APP_DIR>`
5. `updater.exe` executes `<APP_DIR>\LottoLab.exe --release-check`.
6. If exit code is 0: deletes `<APP_DIR>.old` and launches LottoLab.
7. If exit code is non-zero: reverts `<APP_DIR>.old` back to `<APP_DIR>` and restores pre-update database backup.

---

## 6. Offline / Air-Gapped Mode Support

In offline or corporate environments:
- Users download `LottoLab-v0.4.0-win-x64.zip` and `release-manifest.json` on an external storage medium.
- Selecting **Settings > Import Offline Update** allows local ZIP extraction with full SHA-256 and migration guarantees.

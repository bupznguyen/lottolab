# LottoLab Update Trust Model & Cryptographic Verification Architecture

**Version:** 1.0  
**Target Release:** v0.5.0 and beyond  
**Applies to:** Windows x64 Distribution  

---

## 1. Executive Summary

LottoLab is a scientific research and statistical auditing environment designed to maintain verifiable epistemic integrity. Because user installations store append-only prediction ledgers, tamper-evident hash chains, and empirical research registries, the update system must be architected with defensive trust boundaries:

1. **Zero Silent Remote Execution:** The application must never download and execute arbitrary binaries in the background without explicit user authorization and verification.
2. **Asymmetric Release Authentication:** Release manifests and archives must be signed by an offline-held release private key, verifiable via a pre-baked public key.
3. **Data Preservation Invariant:** Updates must never overwrite, modify, or truncate the user's research databases, backups, logs, or reports.
4. **Mandatory Pre-Update Safety Snapshots:** Any update or migration must create a verified SQLite online backup (`pre_update`) before touching binaries.

---

## 2. Threat Model & Adversarial Mitigations

| Threat | Adversarial Attack Vector | LottoLab Mitigation |
|---|---|---|
| **Man-in-the-Middle (MITM)** | Attacker intercepts HTTP/DNS and delivers backdoored binary | Enforce HTTPS exclusively for update manifest retrieval. Require cryptographic signature verification on update payload. |
| **Mirror Compromise** | Public distribution mirror or CDN is compromised and serves modified archive | Manifest signature mismatch stops download. SHA-256 validation of the archive fails prior to extraction. |
| **Unsigned Binary Execution** | Unsigned or unverified binaries downloaded automatically | **Refusal Policy:** If signature status is `NOT_CONFIGURED` or invalid, the updater disables automatic download/install and outputs `UPDATE_AVAILABLE_BUT_MANUAL_INSTALL_REQUIRED`. |
| **Upgrade Database Corruption** | Incompatible schema migration damages existing user research data | Mandatory verified pre-update online backup with SHA-256 sidecar. Automated rollback if post-install `--release-check` fails. |
| **Accidental Private Key Leak** | Private signing key shipped inside distributed bundle | The release private key is strictly offline-held (HSM or dedicated offline build machine). Only the public verification key is embedded. |

---

## 3. Cryptographic Verification Pipeline (Target Specification)

```
[Remote Repository]
       │
       ▼ HTTPS
[update-manifest-v1.json] ──► [Manifest Schema & Signature Check]
       │                                 │
       │ (Valid Ed25519 / RSA Signature)   ▼ (Signature Absent / Invalid)
       ▼                                 [DISABLE AUTO-INSTALL]
[Download Archive (.zip)]                [Require Manual User Download]
       │
       ▼
[Verify SHA-256 Checksum]
       │
       ▼
[Trigger Mandatory Pre-Update SQLite Backup]
       │
       ▼
[Stage & Atomic Swap Binaries]
       │
       ▼
[Execute LottoLab.exe --release-check]
       │
       ├─► (PASS) ──► Launch New Version & Retain User Data
       └─► (FAIL) ──► Rollback Binaries & Restore Pre-Update Database
```

---

## 4. Current Phase 5A Operational Status

- **Update Checker:** Fully implemented in GUI (Settings & Backups -> *Check for Updates*).
- **Execution Mode:** **CHECK ONLY** (No automatic installation).
- **Signature Status:** `NOT_CONFIGURED` (Authenticode & manifest release keys not configured on local build machine).
- **Operational Enforcement:** Whenever an update is detected with `signature_status != 'VALID'`, the system issues:
  ```
  UPDATE_AVAILABLE_BUT_MANUAL_INSTALL_REQUIRED
  ```
  and prompts the user to download and verify the official package manually.

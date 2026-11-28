# Security Advisory: LottoLab v0.5.1 Release Signing Key Revocation & Rotation

**Advisory ID:** SEC-2026-001  
**Publication Date:** October 2026  
**Status:** REVOCATION & EMERGENCY KEY ROTATION COMPLETE  
**Affected Version:** LottoLab v0.5.1 (win-x64)  
**Remediation Version:** LottoLab v0.5.2 (win-x64)  

---

## 1. Summary

During the Phase 5.1 release cycle, the passphrase protecting the offline Ed25519 release signing private key (`ed25519-cc3dd797`) was inadvertently exposed to execution logs. Although no physical compromise of the encrypted private key file was observed, in accordance with cryptographic release-signing root-of-trust invariants, **the credential is treated as compromised and has been permanently revoked**.

The release signing root of trust has been rotated to a newly generated keypair in **LottoLab v0.5.2**.

---

## 2. Status of Affected Releases

- **LottoLab v0.4.0:** **UNAFFECTED** (`APPROVED_LOCAL_STABLE`)
- **LottoLab v0.5.0:** **UNAFFECTED** (`APPROVED_CONTROLLED_UNSIGNED_DISTRIBUTION`)
- **LottoLab v0.5.1:** **REVOKED (`REVOKED_DO_NOT_DISTRIBUTE`)**
  - Artifacts signed with `ed25519-cc3dd797` are no longer recognized as trusted.
  - The client release verifier and update checker reject any manifests signed by this key with status `UPDATE_SIGNING_KEY_REVOKED` / `KEY_REVOKED`.
- **LottoLab v0.5.2:** **SECURITY KEY ROTATION RELEASE** (Active Trust Root)

---

## 3. Impact Assessment

- **Scientific Integrity:** The underlying statistical research core (11 modules, hypergeometric theoretical baselines, Phase 2.1 holdout evidence) remains 100% frozen, cryptographically verified, and unaffected.
- **User Research Data:** User databases (`lottolab.db`), prediction ledgers, backtest records, and forward validation ledgers remain completely intact and unaffected.
- **Application Security:** Binaries signed with the retired key cannot authorize new updates or modify user installations.

---

## 4. Remediation & Trust Bootstrap Instructions

Because an installed v0.5.1 binary trusts the old public verification key, **it cannot securely bootstrap trust solely via an update signed by the compromised key**.

Users must upgrade to **LottoLab v0.5.2** via **MANUAL OUT-OF-BAND INSTALLATION**:

1. Do **not** use automated in-app update mechanisms from v0.5.1.
2. Download the verified release archive or installer for **LottoLab v0.5.2** from official distribution channels.
3. Independently verify the SHA-256 checksum of the installer or ZIP against the official published checksum list prior to execution.
4. Execute the v0.5.2 installer. User data in `%LOCALAPPDATA%\LottoLab` will be automatically preserved.

---

## 5. Technical Details of Key Revocation

| Parameter | Compromised / Retired Key |
| :--- | :--- |
| **Key ID** | `ed25519-cc3dd797` |
| **Algorithm** | Ed25519 |
| **SHA-256 Fingerprint** | `cc3dd7970952e356a0acb4afa53623baed815c193efb1bd3f4f174776c5231eb` |
| **Revocation Status** | `REVOKED` |
| **Revocation Reason** | `SIGNING_CREDENTIAL_PASSPHRASE_EXPOSURE` |
| **Private Key Location** | File deleted and key revoked; secure physical erasure not claimed |
| **Keystore Action** | Blacklisted in `REVOKED_RELEASE_KEYS` |

---

## 6. Antivirus Scan Status

- **Windows Defender:** Windows Defender found no threats on v0.5.2 release artifacts.


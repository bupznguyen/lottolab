# Cryptographic Release Trust Architecture

LottoLab v0.5.1 establishes an independent, cryptographic release verification system based on **Ed25519 asymmetric digital signatures** and **SHA-256 release artifact inventories**.

---

## 1. Threat Model & Design Rationale

Traditional software distribution channels frequently rely solely on transport security (HTTPS) or proprietary platform code signing (Microsoft Authenticode):

1. **Transport Security Limitations:** HTTPS protects files in transit between a mirror and the user, but cannot protect against compromised distribution mirrors, altered storage buckets, or unauthorized man-in-the-middle file replacement.
2. **Authenticode Independence:** In independent and clean-room research environments, enterprise Authenticode certificates may not be available. Rather than generating misleading self-signed Authenticode certificates, LottoLab explicitly declares `AUTHENTICODE = NOT_AVAILABLE` and implements application-level Ed25519 cryptographic trust.

---

## 2. Release Trust Architecture

The verification hierarchy operates in three stages:

```
[ Offline Ed25519 Private Key ]
               │ (signs canonical bytes)
               ▼
[ release-manifest-v3.json + release-manifest-v3.sig ]
               │
               │ (verified by embedded public key in lotto_lab/release_keys.py)
               ▼
[ Embedded Trust Keystore (TRUSTED_RELEASE_KEYS) ]
               │
               │ (verifies per-file SHA-256 hashes and byte lengths)
               ▼
[ Release Package (ZIP, Installer, Binaries, Assets) ]
```

### Components:
1. **Offline Signing Private Key:**
   - Resides strictly in `D:\LottoLabSigning\private\lotto-release-ed25519-v2.pem`.
   - Encrypted with PKCS8 format via `BestAvailableEncryption` using a secure passphrase.
   - **Isolation Invariant:** The private key is NEVER committed, copied, or packaged into the application repository or release distributions.
   - Note on retired key (`ed25519-cc3dd797`): file deleted and key revoked; secure physical erasure not claimed.
2. **Embedded Public Verification Key:**
   - Embedded directly in `lotto_lab/release_keys.py`.
   - Contains the public key raw bytes (base64 encoded), key ID, algorithm (`Ed25519`), and SHA-256 fingerprint.
   - Read-only within the client application binary.
3. **Release Manifest V3 (`release-manifest-v3.json`):**
   - Canonical inventory of all distributed artifacts: primary executable, archive ZIP, installer EXE, and every internal runtime component.
   - Contains exact byte sizes and lower-case hex SHA-256 checksums.
   - Signed using Ed25519.
4. **Detached Signature (`release-manifest-v3.sig`):**
   - Base64-encoded 64-byte Ed25519 digital signature of the canonical manifest bytes.

---

## 3. Canonical Manifest Serialization

To ensure deterministic verification across different operating systems, JSON libraries, and Python versions:

1. Dynamic signature elements (`signing`, `signature`, `signature_b64`) are stripped prior to hashing.
2. The remaining JSON object is serialized using strict sorting and minimal separators:
   ```python
   canonical_bytes = json.dumps(cleaned_manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
   ```
3. The Ed25519 signature is generated over `canonical_bytes`.

---

## 4. Release Signing Workflow

To sign a new release:
1. Run the signing tool interactively (passphrase prompt via `getpass.getpass()`; environment variables and CLI arguments for passphrase are prohibited):
   ```cmd
   python tools\sign_release.py release\v0.5.2\release-manifest-v3.json
   ```
2. The tool performs:
   - Interactive passphrase decryption of `D:\LottoLabSigning\private\lotto-release-ed25519-v2.pem`.
   - Canonical serialization of `release-manifest-v3.json`.
   - Ed25519 signature generation.
   - Writing of `release-manifest-v3.sig`.
   - Updating the embedded `signing` section inside `release-manifest-v3.json`.
   - **Immediate self-verification** against `lotto_lab/release_keys.py`.
   - Archiving the signed manifest to `D:\LottoLabSigning\signed-manifests\`.

---

## 5. Client Verification & Manual Update Gate

The client update engine (`lotto_lab/update_checker.py` and `lotto_lab/release_verifier.py`) enforces:

- **Strict Manual Installation Policy:** `can_auto_install` is ALWAYS `False`. Automatic download or execution of binaries is prohibited.
- **Verification States:**
  - `UPDATE_AVAILABLE_VERIFIED`: Signature cryptographically matches embedded trusted public key, and artifact hashes match. User is prompted with download URL for manual install.
  - `UPDATE_AVAILABLE_UNVERIFIED`: Update metadata is unsigned or missing verification proof.
  - `SIGNATURE_INVALID`: Signature verification failed; potential payload tampering or corruption. Execution blocked.
  - `UNKNOWN_SIGNING_KEY`: Manifest is signed by a key not in `TRUSTED_RELEASE_KEYS`.
  - `KEY_REVOKED`: Manifest is signed by an explicitly revoked key.
  - `NO_UPDATE`: Application is currently up-to-date.

---

## 6. Authenticode Status Disclosure

LottoLab binaries are distributed without commercial Authenticode signatures. Windows SmartScreen may present an "Unknown Publisher" prompt upon launch. Users should verify release integrity using the cryptographic tools provided:
```cmd
LottoLab.exe --release-check
```
Or by verifying the detached Ed25519 signature against the published public key.

---

## 7. Antivirus Scan Status

- **Windows Defender:** Windows Defender found no threats on v0.5.2 release artifacts.


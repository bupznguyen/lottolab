# Release Verification Key Lifecycle & Rotation Architecture

This document describes the key lifecycle management, rollover protocol, and emergency revocation procedures for the LottoLab release signing keys.

---

## 1. Key Registry Architecture

Public verification keys are defined in `lotto_lab/release_keys.py` in the `TRUSTED_RELEASE_KEYS` dictionary:

```python
TRUSTED_RELEASE_KEYS = {
    "<key_id>": {
        "key_id": "<key_id>",
        "algorithm": "Ed25519",
        "public_key_raw_b64": "<base64_encoded_raw_32_bytes>",
        "fingerprint_sha256": "<sha256_hex_digest>",
        "status": "ACTIVE" | "RETIRED" | "REVOKED",
        "role": "RELEASE_SIGNING",
        "created_at_utc": "<ISO_timestamp>",
        "description": "..."
    }
}
```

### Key Status Semantics:
- **`ACTIVE`**: Authorized for signing new releases. Verified releases signed by this key are fully accepted.
- **`RETIRED`**: Previously active key that has reached end-of-service without compromise. Releases signed during its active lifecycle remain valid for backwards compatibility, but newer releases must not be signed by this key.
- **`REVOKED`**: Compromised or decommissioned key. **All** releases or manifests signed with this key are immediately rejected with status code `KEY_REVOKED`.

---

## 2. Scheduled Key Rollover Protocol

Release signing keys should be rotated periodically (e.g. annually or per major release cycle).

### Rollover Procedure:
1. **Generate New Keypair:**
   Execute key generation with destination paths for the new key:
   ```powershell
   python tools/generate_release_key.py `
       --private-out D:\LottoLabSigning\private\lotto-release-ed25519-v2.pem `
       --public-out D:\LottoLabSigning\public\lotto-release-ed25519-v2.pub `
       --meta-out D:\LottoLabSigning\public\lotto-release-ed25519-v2.json
   ```
2. **Update Embedded Keystore:**
   In `lotto_lab/release_keys.py`:
   - Add the new key metadata to `TRUSTED_RELEASE_KEYS` with status `"ACTIVE"`.
   - Update `ACTIVE_KEY_ID = "<new_key_id>"`.
   - Change the previous key's status to `"RETIRED"`.
3. **Transition Release:**
   Build and distribute an intermediate version incorporating both keys. Existing clients can verify updates signed by the old key, and new clients will trust both keys.
4. **Decommission Old Signing Key:**
   Move the old private key to cold/offline deep archive.

---

## 3. Emergency Key Revocation Protocol

In the event that an offline private signing key is suspected compromised, exposed, or corrupted:

1. **Immediate Revocation in Keystore:**
   Update `lotto_lab/release_keys.py`:
   - Set compromised key entry status to `"REVOKED"`.
   - Generate an emergency replacement keypair using `tools/generate_release_key.py`.
   - Add the replacement key as `"ACTIVE"` and update `ACTIVE_KEY_ID`.
2. **Impact on Verifiers:**
   Any update check or release check encountering manifests signed with the compromised key will immediately fail with:
   ```
   status_code: KEY_REVOKED
   message: SECURITY ALERT - KEY_REVOKED: Release manifest was signed by a REVOKED key.
   ```
3. **Out-of-Band Notice & Hotfix Release:**
   - Tag an emergency hotfix release signed exclusively with the replacement key.
   - Publish advisory notices on the official project release channel detailing the revoked key fingerprint and the new key fingerprint.
   - Instruct users to verify binaries against the new active public key.

---

## 4. Key Fingerprint Reference

| Key ID | Status | Algorithm | SHA-256 Fingerprint | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `ed25519-89bf2811` | `ACTIVE` | Ed25519 | `89bf28113b30c9f76a337b47f1aad96833d1f9125e0e4abf6d202ef47d29b50f` | Active root key for v0.5.2+ |
| `ed25519-cc3dd797` | `REVOKED` | Ed25519 | `cc3dd7970952e356a0acb4afa53623baed815c193efb1bd3f4f174776c5231eb` | File deleted and key revoked; secure physical erasure not claimed |


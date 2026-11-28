# LottoLab Telemetry & User Privacy Design

**Release Version:** v0.5.1  
**Status in v0.5.1:** **TELEMETRY = NONE** (Zero analytics, zero tracking, zero remote reporting)  

---

## 1. Strict Local Privacy Architecture

In LottoLab v0.5.1 and all planned builds:

- **Zero Tracking:** The application performs **no** network requests on startup, shutdown, computation, or normal execution.
- **Data Confidentiality:** The following user assets are strictly local and **never** transmitted over any network:
  - Lottery ticket selections, filters, and portfolio optimizations
  - Append-only prediction ledger records
  - Forward out-of-sample predictions
  - Imported historical draw datasets
  - SQLite database files (`lottolab.db`)
  - Backups, diagnostics bundles, and local reports
- **Update Checks:** Network communication occurs **only** when the user explicitly clicks "Check for Updates" in the Settings tab, transmitting only a minimal HTTP GET request for release metadata.

---

## 2. Requirements for Any Hypothetical Future Telemetry

Should an optional crash-reporting or telemetry mechanism ever be considered in future major revisions, it must strictly comply with the following 4 pillars:

1. **Opt-In by Default:**
   - Must be disabled out-of-the-box (`telemetry_enabled = False`).
   - May only be enabled via an explicit, unambiguous checkbox in Settings.
   - The user must never be coerced or penalized for keeping telemetry disabled.

2. **Complete Transparency & Inspectability:**
   - The exact JSON payload must be readable locally before transmission.
   - The destination endpoint and protocol must be documented publicly.

3. **Strict Minimality:**
   - Payload may only include sanitized error stack traces and OS architecture info.
   - Exclude all user data, database rows, ticket numbers, and file paths.

4. **Revocability:**
   - Turning off the setting immediately ceases all outbound error logging.

---

## 3. Summary Declaration

```
Current Operational Policy:
TELEMETRY: NONE
ANALYTICS: NONE
REMOTE CRASH REPORTING: NONE
NETWORK ACCESS: USER-TRIGGERED UPDATE METADATA RETRIEVAL ONLY
```

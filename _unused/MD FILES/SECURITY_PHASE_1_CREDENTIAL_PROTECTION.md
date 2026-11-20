# Phase 1 credential protection

Implemented locally on 17 October 2026. Local containment, secret-loading support, scans and commit checks are delivered. Firebase key rotation/revocation, cloud audit review and least-privilege IAM verification remain operator work. No cloud key was created, revoked or certified inactive, and shared Git history was not rewritten.

## Local storage changes

The backend `.env` is now only an absolute `NEXUS_ENV_FILE` pointer. The actual backend environment, two inventoried Firebase credential copies and protected recovery copies live under `C:/Users/transfer/AppData/Local/EHRNexus/secrets`. The directory and its files allow the current Windows account, SYSTEM and Administrators. Source credential files were removed only after byte-for-byte copy verification; they remain recoverable in that external directory. The backend payment keys and webhook secret values were preserved.

The internal AI credential was replaced with 48 cryptographically random bytes and stored as `internal-ai.key`. The external environment now uses `INTERNAL_AI_SECRET_FILE`. A protected copy of the prior environment was retained as `backend.before-ai-rotation.env`. That file contains the correct migrated Firebase path; the earlier `backend.original.env` contains original paths that no longer exist and is for controlled recovery/reference, not direct restoration.

API, calculation worker, report worker, backup CLI and local monitor support the external environment pointer. The AI development loader inherits only `INTERNAL_AI_SECRET` or `INTERNAL_AI_SECRET_FILE` from the backend environment; Firebase and PayMongo credentials do not enter the AI process through that sharing path. Explicit operator process variables take precedence. Production continues to support mounted secret files and ADC/workload identity; development gateway-secret inheritance is disabled in production.

No service was deliberately stopped or restarted. Restart the API, AI and workers together when ready so they all use the new internal credential. An already running process may still have old values in memory. Do not activate live payments or clinical ML as part of this restart.

## Verification commands

Run from the repository root:

```powershell
backend-api/venv/Scripts/python.exe backend-api/scripts/check_secret_storage.py
backend-api/venv/Scripts/python.exe backend-api/scripts/check_local_operations.py --env-file backend-api/.env
backend-api/venv/Scripts/python.exe security-tests/quality/secret_scan.py --local
backend-api/venv/Scripts/python.exe security-tests/quality/secret_scan.py --staged
backend-api/venv/Scripts/python.exe security-tests/quality/secret_scan.py --history
backend-api/venv/Scripts/python.exe Ai-System/start_ai_service.py --check
```

The storage preflight reports known-file placement and permissions without paths, usernames or secret values. It also checks preserved copies in the dedicated external directory. It cannot prove disk encryption, cloud revocation or absence of copies elsewhere. Local file scanning excludes uploads, backups, caches and dependencies; it is not a scan of patient data. Known-secret signature scanning cannot detect every password, token or private clinical value.

`secret_scan.py` scans the Git index by default. `--staged` reads staged blobs, so staging a secret and then removing it only from the working file still fails. `--history` examines all locally available refs and reports rule, path and blob identifier without values. One exact synthetic webhook fixture is exempted only at its specific test-server path; no directory or arbitrary synthetic-looking key is exempted. Exit 0 means no matching findings within scope, 1 means findings, 2 means unavailable/failed scan.

A staged-secret pre-commit hook was installed in `.git/hooks/pre-commit` without replacing the existing Git LFS hooks. The reusable source is `.githooks/pre-commit`; fresh clones must install/integrate it explicitly while preserving existing hooks. Local hooks can be bypassed, so the separate CI credential job also checks the index and all fetched history with full-depth checkout.

## Historical credential gate

History still contains a private-key blob at `backend-api/ehr-nexus-firebase-adminsdk-fbsvc-3e14345175.json`, blob `80dab87ac3cbb16251f2ea8406b345d881900cff`. The history scan intentionally returns findings and the new CI history gate remains blocked. The current Git index and local source scan have no known-secret signature findings at this implementation check; that does not clear the historical disclosure.

The Firebase operator must identify the historical key by its key ID in a restricted local inspection, verify it is deleted/disabled in Google IAM, and review relevant service-account audit activity. Do not copy a private key into chat, issues or CI evidence. Rotate the currently used service-account key through an accountable cloud operation, validate the replacement with minimum required Firebase permissions, update only the protected external credential file, then retire the previous key. Prefer workload identity on a future managed host and separate development and production identities.

Review any other credentials actually disclosed, including internal AI, payment and backup keys, and rotate through their respective owners. Current local AI rotation is staged in configuration; its retirement is complete only after every consumer has restarted. Cloud credential status has not been inferred from filenames, an existing private-key field or an offline copy comparison.

After cloud revocation is verified, coordinate removal of the historical credential with repository owners, including branch/tag refs and downstream clones. History rewriting requires its own explicit authorization and backup/recovery plan. Revoking a key does not erase Git history, and rewriting history does not revoke a key. This implementation deliberately neither rewrites history nor adds an exception pretending the old blob is safe.

## Release and recovery controls

The gateway Dockerfile already copies an explicit runtime allowlist. CI now asserts that release images contain no legacy seed/delete/simulate utilities, administrator bootstrap script or test-account creation utility. Existing checks also exclude `.env` and Firebase credential files. `.gitignore` now covers environment variants and common private key/container formats while retaining `.env.example`.

The PowerShell migration utility defaults to dry run, requires an absolute external destination, rejects reparse paths and refuses overwrite. `-Resume` verifies existing copies and expected environment content before continuing a partially completed migration. Applying only access-list changes avoids taking ownership of administrator-owned legacy sources. Its output never includes secret values.

The separate AI rotation utility refuses an unprotected external directory, creates an exclusive random secret file and atomically replaces the external environment while preserving a restricted recovery copy. Never use a committed example or revert to a credential disclosed in Git as a rollback strategy. Preserve cloud revocation, signatures, clinical history, payment references and audit records.

Local checks use synthetic fixtures and offline configuration reads. A generated secret and passing ACL check do not establish Firebase key validity, working provider credentials, hosted IAM enforcement or independent security acceptance. Previous frozen release packets are stale after these source changes; create a fresh candidate after the remaining remediation phases.

## Local results

The full backend suite passes 574 tests, including 11 new credential-protection regressions. External-file loading, explicit backup/monitor loading, operator variable precedence, AI credential isolation, malformed/recursive pointers, staged-versus-working-file scanning, deleted-key history detection, redaction and local placement checks are covered. The PowerShell migration and rotation ran successfully against the actual local secret files with verified copies; ordinary source copies are removed and all six external credential/configuration/recovery files pass the permission preflight.

The local configuration preflight and AI startup import/authentication check pass. Configuration comparison confirms the payment and other non-AI settings are unchanged, the migrated Firebase credential exists and the backend checkout environment contains only the pointer. The AI secret is now 64 Base64 characters generated from 48 random bytes.

The local source scan and current Git-index scan report zero known-secret findings. The installed Git pre-commit hook runs successfully; synthetic repository regressions verify it has a scanner that detects staged secrets even after a working-file edit. CI YAML parses with eight jobs; the source inventory is regenerated. History remains blocked on the known Firebase key. Release images were not rebuilt locally during this phase; their existing allowlisted copies have a source regression and the new image assertion will run in CI.

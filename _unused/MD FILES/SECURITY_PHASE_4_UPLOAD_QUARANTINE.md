# Security phase 4: upload quarantine and scanning

Implemented locally on 17 October 2026. Hosting and live payment activation remain outside this phase. No historical cloud records were migrated during implementation.

## Behavior

Incoming document bytes first pass the existing bounded format checks, then enter a private `.quarantine` directory inside the private upload store. This directory is outside Flask's static directory and has no HTTP mapping. New physical filenames are random identifiers; the original name stays in protected metadata. Linux permissions are owner-only. Windows quarantine ACLs grant access to the creating service identity, SYSTEM and Administrators, with inherited broad access removed. Run the API and worker under the same intended service identity, and keep their upload directory private.

The application records a SHA-256 source hash, owner, format validation, scan generation, attempts and lease. Server-owned states are **quarantined**, **scanning**, **clean**, **rejected** and **scan-failed**. Historical metadata with no scan state is **unscanned**. Client fields cannot assert clearance or trusted generation; direct client Firestore access to upload metadata remains denied.

Only a successful scanner verdict for the exact unchanged bytes can publish a clean file. Outage, unknown reply, stale signatures, missing source, timeout, source mutation and publication failure keep it unavailable. A stale worker cannot publish a successful metadata result over a newer lease. Existing historical bytes are never overwritten with different content during scanning.

Downloads, previews, attachment linking, clinical observation verification, document review, request approval/release, signatures read from uploaded files and OCR all require eligible clean metadata and matching bytes. Downloads serve the validated in-memory bytes with sandbox/no-store headers. OCR receives validated bytes from the parent worker, and its completion transaction rechecks the source before publishing observations. The child process does not need a second Firebase credential initialization.

Profile images and newly saved inline signature images have a bounded synchronous scan before decoding and saving. Server-rendered PDFs use an explicit **trusted-generation-v1** policy with renderer/source provenance and exact-byte hash. This exemption is callable only by the two server PDF renderers; uploading a PDF through the client does not acquire it. Existing clinical verification and signing requirements remain separate from malware clearance.

## Worker and recovery

The existing background worker now starts an independent upload-security lane. Its due-work query uses the single indexed `nextScanAt` field and a bounded batch; no new composite index is required. Each claim has a three-minute lease. Scanner input is limited to 16 MiB. Adapter operations have deadlines, and a file gets at most five automatic attempts with a five-minute delay after inconclusive scans. Expired claims can recover. Explicit retry respects active leases and cooldowns and retains the original hash rather than laundering changed content.

The patient document screen and laboratory screen include **Upload security and pending files**. Patients see only their own upload records; administrators can review the administrative inventory. The panel distinguishes unavailable status from an empty result, refreshes status and queues permitted retries. A cleared, unattached owner upload can resume the patient submission form. The form retains the same server upload after an ambiguous scan/network response. Selecting a new file starts a new upload deliberately.

The web upload API waits for explicit clearance before returning an attachment to callers. No missing or unknown scan state is interpreted as clean. The document reader uploads and waits before preview/OCR; plain pasted text remains a separately bounded clinical input. A scan can outlast the client wait; refresh its security status instead of uploading a duplicate. Files already rejected must be replaced. A file changed after clearance is blocked and requires a reviewed new source or recovery from a verified backup.

Unattached expiry cleanup removes both published and quarantined copies; linked documents remain retained. Encrypted backup and restore now explicitly include `.quarantine/<filename>` with checksums and path validation. Arbitrary nested directories and symlinks remain rejected. Keeping both original and published clean copies increases storage and backup use; the existing backup memory budget remains enforced.

## Scanner configuration

There is no scanner-bypass mode.

On Windows, the default adapter uses the installed Microsoft Defender service. It checks antivirus enablement, engine/signature identity and the signature update timestamp before scanning. Definitions older than 48 hours, future/unknown timestamps, command failure and unknown status block clearance. Scans use a fixed executable and argument list with remediation disabled; no exclusions or host protection settings are changed. Return code 2 conflates detections and errors, so it is recorded as **scan-failed** rather than claimed to be a definitive malware detection. Only code 0 plus unchanged bytes qualifies for clean. Raw scanner output and document paths are not included in application logs or scan responses.

For Linux, or a clinic choosing ClamAV locally, install a private ClamAV daemon and maintain its official signed databases with `freshclam`. Configure in the protected external backend environment:

```dotenv
UPLOAD_SCANNER=clamav
CLAMAV_HOST=127.0.0.1
CLAMAV_PORT=3310
```

The adapter uses `VERSION` and bounded `INSTREAM` scanning. The host must be loopback or a private literal IP address; do not expose the scanner port publicly. Keep the scanner timezone UTC for signature timestamps. Review [the daemon configuration example](../backend-api/config/clamd.conf.example) against the installed ClamAV version and service paths. Apply process/container resource limits appropriate to the host when operating the scanner. A missing daemon or stale definitions leaves uploads quarantined.

No actual ClamAV service was installed or certified in this phase. Real acceptance was performed against the existing local Microsoft Defender runtime. Clinic operation still needs acceptance under the actual service identity and chosen scanner configuration. Confirm the scanner's existing cloud-sample/data-handling policies are appropriate for clinic documents; this implementation does not modify host antivirus policy or send files to an application-level public scanning service.

Restart the **backend API and background worker** after updating the application. On this Windows development machine, the installed Defender adapter is selected by default, without API keys. Keep the worker running so uploads can progress beyond quarantine.

## Historical inventory and controlled backfill

Existing files do not receive a grandfathered clearance. Signed clinical records, source documents and audit events are not rewritten. Local inventory found three flat files needing metadata review; this was a filesystem-only check, not a cloud metadata inventory.

From the repository root, a local, read-only summary is available with:

```powershell
.\backend-api\venv\Scripts\python.exe backend-api/scripts/inventory_upload_security.py --local
```

For a bounded metadata inventory against the configured project, run the script without `--local`. It reports counts and stores a private continuation when another page exists; `--resume` continues it. Filenames and clinical contents are not printed. Review an encrypted backup and reconcile ownership/orphan files before backfill. Untracked files do not acquire inferred ownership or patient relationships.

Applying a reviewed batch requires maintenance mode and the exact project identifier:

```powershell
.\backend-api\venv\Scripts\python.exe backend-api/scripts/inventory_upload_security.py --apply --project YOUR_EXACT_PROJECT --limit 100
```

Set `MAINTENANCE_MODE=true` using the existing maintenance procedure first. Repeat with `--resume` for subsequent batches. This only records the original hash and queues scanning; it does not mark files clean, change clinical content or sign records. Return to the reviewed normal maintenance setting and restart the worker to process queued files. Missing/unsafe files and ownership questions require administrative review. Historical cloud apply was deliberately not executed during development.

## Verification

- Full backend regression suite: 610 passing tests, including 15 dedicated quarantine tests with controlled scanner outcomes.
- Real Firestore integration: 40 passing transaction tests, including exclusive scan claims, cross-patient denial and post-clearance hash invalidation.
- Real local scanner acceptance: harmless generated PDF cleared by Microsoft Defender engine `1.1.26090.9`; EICAR remained blocked with the conservative `threat-or-scan-error` classification. This confirms fail-closed behavior, not a claim to distinguish all threat/error outcomes.
- All 640 browser tests passed. Coverage exercises explicit clean-only upload return, retained upload references after failures, recovery controls, account switches and preview/OCR ordering. All 20 direct Firestore rules tests passed. Production build and lint passed; lint retains the existing 38 warnings with no errors.
- Public bundle and local known-secret-signature scans found no matches. Android API contracts remain matched; existing native flows do not add a direct unscanned file-upload path.

Real antivirus acceptance can be repeated explicitly:

```powershell
.\backend-api\venv\Scripts\python.exe backend-api/scripts/check_upload_scanner.py
```

This uses harmless generated content and the standard harmless EICAR fixture. Host antivirus may intercept the fixture. It does not turn off protection, create exclusions or use clinic data. A successful acceptance requires harmless content to clear as well as EICAR to remain blocked. Scanner absence cannot produce a passing acceptance simply by blocking everything.

References: [Microsoft Defender command-line scan semantics](https://learn.microsoft.com/en-us/defender-endpoint/command-line-arguments-microsoft-defender-antivirus), [ClamAV daemon protocol](https://docs.clamav.net/manual/Usage/ClamdProtocol.html), [ClamAV signature management](https://docs.clamav.net/manual/Usage/SignatureManagement.html).

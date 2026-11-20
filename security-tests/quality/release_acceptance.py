"""Local release evidence and pilot gate. Offline; never deploys, enables ML or charges money."""
import argparse
import hashlib
import json
import platform
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
from inventory import inventory
from pilot_acceptance import assess_pilot, pilot_template, instant, number

SCOPE = {'environment': 'local-supervised', 'hosting': 'deferred', 'payments': 'sandbox-only',
         'clinicalML': 'disabled', 'automaticVerification': False, 'automaticPrescribing': False}
GATES = {
    'reproducible-build': ('release-engineer',),
    'independent-security': ('security-reviewer',),
    'clinical-workflows': ('physician',),
    'document-review': ('physician',),
    'cross-role': ('acceptance-reviewer',),
    'accessibility': ('accessibility-reviewer',),
    'load-and-fault': ('operations-reviewer',),
    'sandbox-reconciliation': ('payment-reviewer',),
    'restore': ('operations-reviewer',),
    'android-devices': ('device-reviewer',),
    'operator-training-rollback': ('clinic-owner',),
}
CATEGORIES = {
    'frontend-usability': ('cross-role', 'accessibility', 'android-devices'),
    'backend-integrity': ('reproducible-build', 'load-and-fault', 'restore', 'cross-role'),
    'security-privacy': ('independent-security', 'android-devices'),
    'ai-document-safeguards': ('clinical-workflows', 'document-review'),
    'testing-operations': ('reproducible-build', 'load-and-fault', 'restore', 'sandbox-reconciliation', 'operator-training-rollback'),
}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False, separators=(',', ':')).encode()).hexdigest()


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def candidate():
    """Hash allowlisted source/config versions, never .env, uploads, service keys or patient data."""
    result = inventory()['sourceHashes']
    for path in sorted((ROOT/'_unused/MD FILES').glob('*.md')):
        result[path.relative_to(ROOT).as_posix()] = hashlib.sha256(path.read_text(encoding='utf-8-sig').replace('\r\n', '\n').encode()).hexdigest()
    for folder in ('android-app',):
        for name in ('gradlew', 'gradlew.bat', 'gradle.properties', 'gradle/wrapper/gradle-wrapper.properties',
                     'gradle/wrapper/gradle-wrapper.jar', 'app/proguard-rules.pro'):
            path = ROOT/folder/name
            if path.is_file(): result[path.relative_to(ROOT).as_posix()] = sha(path)
    for name in ('frontend-web/index.html', 'backend-api/requirements.txt', 'Ai-System/requirements.txt'):
        path = ROOT/name
        if path.is_file(): result[name] = sha(path)
    for folder in ('frontend-web/src', 'frontend-web/public', 'android-app/app/src'):
        for path in sorted((ROOT/folder).rglob('*')):
            if path.is_file() and path.suffix.lower() in ('.svg', '.png', '.jpg', '.jpeg', '.webp', '.ico', '.woff', '.woff2', '.ttf', '.html'):
                result[path.relative_to(ROOT).as_posix()] = sha(path)
    return {'sourceHashes': dict(sorted(result.items())), 'scope': SCOPE}


def evidence_file(relative):
    if not isinstance(relative, str) or '\\' in relative or ':' in relative:
        raise ValueError('Evidence requires a repository-relative report path')
    path = ROOT/relative
    if (not relative.startswith(('.cache/quality/', '_unused/MD FILES/')) or '..' in Path(relative).parts or
            path.suffix not in ('.json', '.md', '.log', '.txt') or
            any(p.is_symlink() or p.is_junction() for p in (path, *path.parents)) or
            not path.is_file() or path.stat().st_size > 32*1024*1024):
        raise ValueError('Evidence must be an existing bounded local report, not credentials or patient files')
    if ROOT.resolve() not in path.resolve().parents:
        raise ValueError('Evidence is outside the workspace')
    return path


def freeze(label, prepared_by):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}', label):
        raise ValueError('Use a short nonclinical release label')
    if not isinstance(prepared_by, str) or not prepared_by.strip():
        raise ValueError('Name the packet preparer; independent reviewers must be different people')
    frozen = candidate()
    def git(*args):
        return subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    identity = {'candidate': frozen, 'candidateHash': digest(frozen), 'frozenAt': datetime.now(timezone.utc).isoformat(),
                'label': label, 'preparedBy': prepared_by, 'gitRevision': git('rev-parse', 'HEAD'), 'dirty': bool(git('status', '--porcelain')),
                'toolRuntime': {'python': platform.python_version(), 'node': subprocess.run(['node', '--version'], capture_output=True, text=True, check=True).stdout.strip()}}
    return {'schemaVersion': 1, 'freeze': identity, 'freezeHash': digest(identity),
            'evidence': [], 'findings': [], 'pilot': pilot_template(identity['candidateHash']),
            'scores': {key: None for key in CATEGORIES},
            'releaseDecision': {'decision': 'pending', 'approvedBy': None, 'approvedAt': None, 'packetHash': None},
            'instructions': 'No approval is prefilled. A hash is integrity evidence, not a signature or professional-credential check.'}


def body_hash(packet):
    return digest({k:v for k,v in packet.items() if k != 'releaseDecision'})


def assess(packet, now=None):
    """Untrusted/malformed evidence fails closed; output contains IDs/metrics, not source contents."""
    try:
        return _assess(packet, now or datetime.now(timezone.utc))
    except (TypeError, KeyError, ValueError, AttributeError, OSError, OverflowError):
        return {'accepted': False, 'issues': ['Evidence is malformed or unavailable; correct the packet and reassess'],
                'scores': {key:None for key in CATEGORIES}, 'activation': 'unchanged'}


def _assess(packet, now):
    issues = []
    frozen = packet['freeze']; candidate_hash = frozen['candidateHash']
    if packet.get('schemaVersion') != 1 or packet['freezeHash'] != digest(frozen) or candidate_hash != digest(frozen['candidate']):
        issues.append('Release candidate identity was altered; freeze a new candidate')
    if frozen['candidate']['scope'] != SCOPE:
        issues.append('This tool supports only local supervised sandbox scope with clinical ML disabled')
    current = candidate()
    if frozen['candidate'] != current:
        issues.append('Source/configuration/documents changed after freeze; rerun affected checks and rebind evidence')
    at = instant(frozen['frozenAt'])
    if not frozen.get('preparedBy'): issues.append('The packet preparer must be identified')
    if at > now: issues.append('Candidate freeze is in the future')
    records = packet.get('evidence') or []
    ids, accepted, accepted_gates = set(), {}, {}
    for record in records:
        required = {'id', 'gate', 'candidateHash', 'path', 'sha256', 'observedAt', 'result', 'review', 'details'}
        if not isinstance(record, dict) or set(record) != required:
            issues.append('Evidence record schema is invalid'); continue
        key = record['id']; gate = record['gate']; review = record['review']
        if not isinstance(key, str) or not re.fullmatch(r'[A-Za-z0-9-]{1,64}', key) or key in ids:
            issues.append('Evidence IDs must be unique deidentified labels'); continue
        ids.add(key)
        problem = []
        if gate not in GATES or record['candidateHash'] != candidate_hash or record['result'] != 'passed':
            problem.append('gate/candidate/result')
        if (set(review) != {'reviewedBy', 'role', 'independent', 'reviewedAt'} or not review['reviewedBy'] or
                review['role'] not in GATES.get(gate, ()) or review['independent'] is not True or
                review['reviewedBy'] == frozen.get('preparedBy')):
            problem.append('independent qualified review')
        if not at <= instant(record['observedAt']) <= instant(review['reviewedAt']) <= now:
            problem.append('review order')
        if sha(evidence_file(record['path'])) != record['sha256']:
            problem.append('report hash')
        details = record['details']
        if gate == 'reproducible-build' and not (details.get('cleanCheckout') is True and details.get('requiredChecksPassed') is True and
                isinstance(details.get('buildHashes'), dict) and details['buildHashes'] and
                all(isinstance(x, str) and re.fullmatch('[a-f0-9]{64}', x) for x in details['buildHashes'].values())):
            problem.append('clean-checkout build hashes and required checks')
        flags = {
            'independent-security': ('authorizationRetested', 'privacyReviewed'),
            'clinical-workflows': ('signingReviewed', 'calculatorLimitationsAccepted', 'manualPrescribingReviewed', 'mlDisabled'),
            'document-review': ('representativeSourcesReviewed', 'fieldSeverityCriteriaMet', 'manualPatientComparison', 'noAutomaticVerification'),
            'cross-role': ('allFourRolesObserved', 'failedSaveAndConflictRetested'),
            'accessibility': ('humanScreenReaderReviewed', 'largeTextAndKeyboardReviewed', 'incompleteAutomatedChecksResolved'),
            'load-and-fault': ('approvedVolumeTested', 'workerAndDependencyFaultsRetested'),
            'sandbox-reconciliation': ('actualProviderSandboxReviewed', 'walletCardRefundAndLateCallbacksReviewed', 'noLiveCollection'),
            'restore': ('databaseAndAttachmentsRestored', 'identityRecoveryReviewed', 'recoveryObjectivesApprovedAndMet'),
            'android-devices': ('physicalDevicesReviewed', 'sessionLifecycleReviewed', 'crossDeviceConflictReviewed'),
            'operator-training-rollback': ('ownersAssigned', 'trainingCompleted', 'rollbackRehearsed'),
        }
        if any(details.get(flag) is not True for flag in flags.get(gate, ())): problem.append('required scenario acceptance')
        if problem: issues.append('Evidence ' + key + ' is incomplete: ' + ', '.join(problem))
        else: accepted[key] = record; accepted_gates.setdefault(gate, []).append(key)
    for gate in GATES:
        if gate not in accepted_gates: issues.append('Acceptance missing: ' + gate)
    findings = packet.get('findings')
    if not isinstance(findings, list): issues.append('An explicit findings register is required')
    else:
        finding_ids = set()
        for row in findings:
            if set(row) != {'id', 'severity', 'status', 'owner', 'firstObservedAt', 'resolvedAt', 'retestEvidenceId'} or not row['id'] or row['id'] in finding_ids or not row['owner'] or row['severity'] not in ('critical', 'high', 'medium', 'low') or row['status'] not in ('open', 'resolved', 'accepted-risk'):
                issues.append('Findings require unique IDs, severity, ownership and retest status'); continue
            finding_ids.add(row['id'])
            if row['severity'] in ('critical', 'high') and (row['status'] != 'resolved' or row['retestEvidenceId'] not in accepted):
                issues.append('Unresolved or untested critical/high finding: ' + row['id'])
            if not instant(row['firstObservedAt']) <= now: issues.append('Finding observation is in the future')
            if row['status'] == 'resolved':
                if (row['retestEvidenceId'] not in accepted or not instant(row['firstObservedAt']) <= instant(row['resolvedAt']) <=
                        instant(accepted[row['retestEvidenceId']]['observedAt'])):
                    issues.append('Finding retest must follow its resolution: ' + row['id'])
    pilot = assess_pilot(packet.get('pilot'), candidate_hash, now)
    issues.extend(pilot['issues'])
    pilot_data = packet.get('pilot') or {}; plan = pilot_data.get('plan') or {}
    for key in [plan.get('rollbackProcedureEvidenceId'), *(plan.get('trainingEvidenceIds') or []),
                *(x.get('retestEvidenceId') for x in pilot_data.get('incidents', []) if x.get('severity') in ('critical', 'high'))]:
        if key not in accepted: issues.append('Pilot training/rollback/retest report is not accepted evidence')
    for incident in pilot_data.get('incidents', []):
        if incident.get('resolved') is True and incident.get('severity') in ('critical', 'high'):
            report = accepted.get(incident.get('retestEvidenceId'))
            if not report or instant(report['observedAt']) < instant(incident['resolvedAt']):
                issues.append('Pilot incident retest must follow its resolution')
    scores = {key:None for key in CATEGORIES}
    assessments = packet.get('scores') or {}
    if set(assessments) != set(CATEGORIES): issues.append('Every engineering category requires separate reassessment')
    for key, gates in CATEGORIES.items():
        rating = assessments.get(key)
        if not isinstance(rating, dict) or set(rating) != {'score', 'reviewedBy', 'independent', 'reviewedAt', 'rubricPath', 'rubricSha256', 'evidenceIds'}:
            issues.append('Score remains unassigned: ' + key); continue
        references = rating['evidenceIds']
        if (not number(rating['score']) or not 0 <= rating['score'] <= 10 or not rating['reviewedBy'] or
                rating['independent'] is not True or rating['reviewedBy'] == frozen.get('preparedBy') or not pilot['passed'] or
                not isinstance(references, list) or not references or any(x not in accepted for x in references) or
                any(gate not in {accepted[x]['gate'] for x in references if x in accepted} for gate in gates) or
                any(instant(accepted[x]['review']['reviewedAt']) > instant(rating['reviewedAt']) for x in references if x in accepted) or
                sha(evidence_file(rating['rubricPath'])) != rating['rubricSha256'] or
                not instant(pilot_data['review']['reviewedAt']) <= instant(rating['reviewedAt']) <= now):
            issues.append('Score evidence is incomplete: ' + key); continue
        scores[key] = rating['score']
        if rating['score'] < 9: issues.append('Category remains below 9/10: ' + key)
    decision = packet.get('releaseDecision') or {}
    if (set(decision) != {'decision', 'approvedBy', 'approvedAt', 'packetHash'} or
            decision.get('decision') != 'approve-local-supervised-scope' or not decision.get('approvedBy') or
            decision.get('approvedBy') != plan.get('approvedBy') or
            decision.get('packetHash') != body_hash(packet)):
        issues.append('Clinic owner must approve this exact packet and limited scope after reviews')
    else:
        approval = instant(decision['approvedAt'])
        review_times = [instant(x['review']['reviewedAt']) for x in accepted.values()]
        review_times.extend(instant(x['reviewedAt']) for x in assessments.values() if isinstance(x, dict))
        if not at <= approval <= now or any(t > approval for t in review_times):
            issues.append('Clinic-owner release approval must follow all reviews')
    return {'accepted': not issues, 'candidateHash': candidate_hash, 'scope': SCOPE,
            'issues': sorted(set(issues)), 'acceptedGates': sorted(accepted_gates), 'scores': scores,
            'pilot': pilot, 'packetHashForOwnerReview': body_hash(packet), 'activation': 'unchanged',
            'limitations': 'Recorded attestations and hashes do not verify reviewer credentials or evidence authenticity. No deployment, money collection or clinical ML activation is performed.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    start = commands.add_parser('freeze'); start.add_argument('--label', required=True); start.add_argument('--prepared-by', required=True); start.add_argument('--output', type=Path, required=True)
    check = commands.add_parser('assess'); check.add_argument('--packet', type=Path, required=True); check.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        result = freeze(args.label, args.prepared_by) if args.command == 'freeze' else assess(json.loads(args.packet.read_text(encoding='utf-8-sig')))
        with args.output.open('x', encoding='utf-8') as stream: json.dump(result, stream, indent=2, allow_nan=False)
        print(json.dumps({'command': args.command, 'accepted': result.get('accepted', False), 'candidateHash': result.get('candidateHash') or result.get('freeze', {}).get('candidateHash'), 'output': str(args.output)}))
        return int(args.command == 'assess' and not result['accepted'])
    except (ValueError, OSError, subprocess.SubprocessError):
        print('Packet unavailable/invalid or output already exists. Use a new output path; no clinic state was changed.', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())

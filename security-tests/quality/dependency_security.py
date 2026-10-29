"""Fail-closed lockfile audits. Emit allowlisted metadata, never tool stderr/config."""
import argparse
import hashlib
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
SEVERITIES = ('info', 'low', 'moderate', 'high', 'critical')


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r'[@A-Za-z0-9][@A-Za-z0-9_./+:-]{0,199}', value):
        raise ValueError('Invalid advisory metadata')
    return value


def npm_summary(data):
    if not isinstance(data, dict) or data.get('error') or data.get('auditReportVersion') != 2:
        raise ValueError('Unavailable npm audit')
    findings = data.get('vulnerabilities')
    metadata = data.get('metadata')
    counts = metadata.get('vulnerabilities') if isinstance(metadata, dict) else None
    if not isinstance(findings, dict) or not isinstance(counts, dict):
        raise ValueError('Incomplete npm audit')
    if any(type(counts.get(k)) is not int or counts[k] < 0 for k in (*SEVERITIES, 'total')):
        raise ValueError('Invalid advisory counts')
    if counts['total'] != sum(counts[k] for k in SEVERITIES) or counts['total'] != len(findings):
        raise ValueError('Inconsistent advisory counts')
    result = []
    actual = dict.fromkeys(SEVERITIES, 0)
    for name, row in findings.items():
        if not isinstance(row, dict):
            raise ValueError('Invalid advisory record')
        severity = row.get('severity')
        if severity not in SEVERITIES:
            raise ValueError('Unknown advisory severity')
        actual[severity] += 1
        result.append({'package': identifier(name), 'severity': severity})
    if any(actual[k] != counts[k] for k in SEVERITIES):
        raise ValueError('Inconsistent advisory severity')
    return {'available': True, 'passed': not (counts['high'] or counts['critical']),
            'counts': {k: counts[k] for k in (*SEVERITIES, 'total')}, 'findings': sorted(result, key=lambda r: r['package'])}


def python_summary(data):
    if not isinstance(data, dict) or not isinstance(data.get('dependencies'), list) or not data['dependencies']:
        raise ValueError('Unavailable Python audit')
    findings = []
    for row in data['dependencies']:
        if not isinstance(row, dict) or row.get('skip_reason') or not isinstance(row.get('vulns'), list):
            raise ValueError('Skipped Python dependency')
        for vuln in row['vulns']:
            if not isinstance(vuln, dict):
                raise ValueError('Invalid Python advisory record')
            findings.append({'package': identifier(row['name']), 'advisory': identifier(vuln['id']),
                             'fixVersions': [identifier(v) for v in vuln.get('fix_versions', [])]})
    # pip-audit does not supply reliable severity. Block every known finding.
    return {'available': True, 'passed': not findings, 'findingCount': len(findings), 'findings': findings}


def run_audit(command, cwd, parser):
    try:
        result = subprocess.run(command, cwd=cwd, capture_output=True, timeout=180)
        if result.returncode not in (0, 1):
            raise ValueError('Audit failed')
        parsed = parser(json.loads(result.stdout.decode('utf-8-sig')))
        if result.returncode == 1 and not parsed.get('findings'):
            raise ValueError('Audit failure without findings')
        return parsed
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        return {'available': False, 'passed': False, 'reason': 'Audit could not be completed; inspect the tool/network locally. No successful clearance is implied.'}


def supply_chain_policy(root=ROOT):
    workflow = (root / '.github/workflows/ci.yml').read_text(encoding='utf-8')
    uses = re.findall(r'^\s*-?\s*uses:\s*(\S+)', workflow, re.M)
    pins = bool(uses) and all(re.fullmatch(r'[\w-]+/[\w/-]+@[a-f0-9]{40}', value) for value in uses)
    images = []
    for name in ('backend-api', 'Ai-System', 'frontend-web'):
        sources = re.findall(r'^FROM\s+(\S+)', (root / name / 'Dockerfile').read_text(), re.M)
        images.extend(sources)
    for name in ('docker-compose.yml', 'compose.production.yml'):
        images.extend(re.findall(r'^\s*image:\s*(\S+)', (root / name).read_text(), re.M))
    return {'available': True, 'passed': pins and bool(images) and all(re.fullmatch(r'[^\s@]+@sha256:[a-f0-9]{64}', v) for v in images),
            'actionCount': len(uses), 'imageCount': len(images), 'immutableActionPins': pins}


def tooling_review(audit, policy, lock_bytes, now=None):
    """A moderate review never permits high/critical or a changed dependency graph."""
    try:
        now = now or datetime.now(timezone.utc)
        expiry = datetime.fromisoformat(policy['expiresAt'])
        packages = sorted(row['package'] for row in audit['findings'])
        valid = (audit['available'] and audit['passed'] and bool(policy['owner'])
                 and bool(policy['exposure']) and bool(policy['mitigation'])
                 and expiry.tzinfo is not None and now < expiry
                 and policy['lockSha256'] == hashlib.sha256(lock_bytes).hexdigest()
                 and packages == sorted(policy['packages'])
                 and all(row['severity'] == 'moderate' for row in audit['findings']))
        return {'available': True, 'passed': bool(valid), 'reviewedPackageCount': len(packages),
                'expiresAt': expiry.isoformat(), 'scope': 'Moderate test-tooling only; no high/critical bypass'}
    except (KeyError, TypeError, ValueError):
        return {'available': False, 'passed': False, 'reason': 'Moderate tooling review is missing, expired or does not match this exact lockfile.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / '.cache/quality/dependency-security.json')
    args = parser.parse_args()
    npm = shutil.which('npm.cmd' if sys.platform == 'win32' else 'npm') or 'npm'
    checks = {'supplyChainPins': supply_chain_policy()}
    for name, folder, runtime in [('webFull', 'frontend-web', False), ('webRuntime', 'frontend-web', True), ('testTooling', 'security-tests', False)]:
        command = [npm, 'audit', '--package-lock-only', '--ignore-scripts', '--json']
        if runtime:
            command.append('--omit=dev')
        checks[name] = run_audit(command, ROOT / folder, npm_summary)
    try:
        policy = json.loads((ROOT / 'security-tests/quality/dependency-tooling-review.json').read_text())
        checks['toolingModerateReview'] = tooling_review(checks['testTooling'], policy, (ROOT / 'security-tests/package-lock.json').read_bytes())
    except (OSError, ValueError):
        checks['toolingModerateReview'] = {'available': False, 'passed': False, 'reason': 'Required tooling review unavailable.'}
    for name, lock in [('backendPython', 'backend-api/requirements.lock.txt'), ('aiPython', 'Ai-System/requirements.lock.txt'), ('auditPython', 'security-tests/quality/requirements-audit.lock.txt')]:
        checks[name] = run_audit([sys.executable, '-m', 'pip_audit', '--no-deps', '--disable-pip', '-r', str(ROOT / lock), '-f', 'json'], ROOT, python_summary)
    passed = all(v['passed'] for v in checks.values())
    report = {'schemaVersion': 1, 'checkedAt': datetime.now(timezone.utc).isoformat(), 'passed': passed,
              'scope': 'Exact npm/Python locks, CI action pins and release base-image pins; image OS/library scanning is a separate required CI gate.',
              'checks': checks, 'secretsPrinted': False}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'passed': passed, 'checks': {k: {'available': v['available'], 'passed': v['passed']} for k, v in checks.items()}}))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())

"""Read-only local secret placement/permissions check; never prints values or paths."""
import argparse
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from clinical_core.runtime_secrets import local_environment_values

def restricted(path):
    if os.name != 'nt':
        return not bool(path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO))
    # Use SIDs: localized group names must not evade detection. Return only a
    # boolean, not usernames, ACL text, command stderr or credential paths.
    code = """$ErrorActionPreference='Stop';$p=$env:EHR_SECRET_CHECK_PATH;$a=Get-Acl -LiteralPath $p;$me=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value;$ok=@($me,'S-1-5-18','S-1-5-32-544');$bad=@($a.Access | Where-Object {$_.AccessControlType -eq 'Allow' -and $_.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value -notin $ok -and ([int]$_.FileSystemRights -band 1180083)});if($bad.Count -eq 0){'true'}else{'false'}"""
    result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', code],
        env={**os.environ, 'EHR_SECRET_CHECK_PATH': str(path)}, capture_output=True, timeout=15)
    return result.returncode == 0 and result.stdout.strip() == b'true'

def inside(path, root):
    return path == root or root in path.parents

def inspect(root=ROOT):
    root = Path(root).resolve()
    findings = []
    paths = set()
    env = local_environment_values(root/'backend-api')
    pointer = os.environ.get('NEXUS_ENV_FILE') or env.get('NEXUS_ENV_FILE')
    if pointer:
        external = Path(pointer).resolve()
        paths.add(external)
        # Include preserved migration copies and credentials in the same
        # dedicated directory, even when they are not the active credential.
        paths.update(p.resolve() for p in external.parent.iterdir() if p.is_file())
    # Flags only: never include values from the resolved configuration.
    for name in ('FIREBASE_SERVICE_ACCOUNT_KEY_PATH', 'GOOGLE_APPLICATION_CREDENTIALS', 'INTERNAL_AI_SECRET_FILE',
                 'PAYMONGO_SECRET_KEY_FILE', 'PAYMONGO_WEBHOOK_SECRET_FILE', 'PAYMONGO_WEBHOOK_SECRET_PREVIOUS_FILE', 'INVITATION_SMTP_PASSWORD_FILE'):
        value = os.environ.get(name) or env.get(name)
        if value:
            path = Path(value)
            paths.add((path if path.is_absolute() else root/'backend-api'/path).resolve())
    for folder in (root, root/'backend-api', root/'Ai-System'):
        if folder.is_dir():
            paths.update(p.resolve() for p in folder.glob('*firebase-adminsdk*.json'))
            paths.update(p.resolve() for p in folder.glob('serviceAccountKey.json'))
            local_env = folder/'.env'
            if local_env.is_file():
                from dotenv import dotenv_values
                values = dotenv_values(local_env)
                if any(values.get(k) for k in ('INTERNAL_AI_SECRET', 'PAYMONGO_SECRET_KEY', 'PAYMONGO_WEBHOOK_SECRET', 'INVITATION_SMTP_PASSWORD')):
                    paths.add(local_env.resolve())
                    findings.append({'rule': 'inline-secret-in-checkout'})
    for index, path in enumerate(sorted(paths), 1):
        if inside(path, root):
            findings.append({'resource': index, 'rule': 'secret-in-checkout'})
        if not path.is_file():
            findings.append({'resource': index, 'rule': 'secret-file-unavailable'})
        elif not restricted(path) or not restricted(path.parent):
            findings.append({'resource': index, 'rule': 'broad-secret-permissions'})
    return {'scope': 'local-secret-storage', 'checkedFiles': len(paths), 'passed': not findings,
            'findings': findings, 'cloudRevocationVerified': False, 'secretsPrinted': False,
            'limitations': 'Checks known locations and configured secret files; cannot prove cloud revocation, disk encryption or absence of copies.'}

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        report = inspect()
        print(json.dumps(report, indent=2))
        raise SystemExit(0 if report['passed'] else 1)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        print(json.dumps({'passed': False, 'message': 'Secret preflight unavailable; review configuration and local permissions.', 'secretsPrinted': False}))
        raise SystemExit(2)

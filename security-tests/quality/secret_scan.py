"""Offline high-confidence secret scan. Output contains paths/rules, never values."""
import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAX_BYTES = 64 * 1024 * 1024
PATTERNS = {
    'private-key': re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----[\r\n\\n]+[A-Za-z0-9+/=]{32,}'),
    'paymongo-secret': re.compile(rb'\bsk_(?:live|test)_[A-Za-z0-9_-]{16,}'),
    'paymongo-webhook-secret': re.compile(rb'\bwhsk_[A-Za-z0-9_-]{16,}'),
    'google-access-token': re.compile(rb'\bya29\.[A-Za-z0-9_-]{30,}'),
    # Firebase web keys can be public client configuration, but their provider
    # restrictions still need review. Never infer safety from a variable name.
    'google-api-key-review': re.compile(rb'\bAIza[A-Za-z0-9_-]{35}(?![A-Za-z0-9_-])'),
    'github-token': re.compile(rb'\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})'),
    'aws-access-key': re.compile(rb'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b'),
}

def rules(data, path=None):
    # One exact inert test fixture is recognized only at its test-server path.
    # Never exempt a directory, arbitrary synthetic-looking value or real key.
    fixture = b'whsk_' + b'quality_synthetic'
    result = []
    for name, pattern in PATTERNS.items():
        matches = list(pattern.finditer(data))
        if any(not (path == 'security-tests/quality/server.py' and name == 'paymongo-webhook-secret'
                    and match.group() == fixture) for match in matches):
            result.append(name)
    return result

def git(root, *args):
    result = subprocess.run(['git', '-C', str(root), *args], capture_output=True, timeout=120)
    if result.returncode:
        raise ValueError('Git scan unavailable')
    return result.stdout

def scan_git(root, staged=False, history=False):
    findings = []
    count = 0
    # Enumerate Git blobs, not working-directory paths: staged scans cannot miss
    # a secret that was staged and subsequently removed from the local file.
    if history:
        refs = []
        for line in git(root, 'rev-list', '--objects', '--all').splitlines():
            parts = line.split(b' ', 1)
            if len(parts) == 2:
                refs.append((parts[0].decode('ascii'), parts[1].decode('utf-8', 'replace')))
    else:
        changed = None
        if staged:
            changed = set(git(root, 'diff', '--cached', '--name-only', '--diff-filter=ACMR', '-z').split(b'\0'))
        refs = []
        for entry in git(root, 'ls-files', '--stage', '-z').split(b'\0'):
            if not entry:
                continue
            metadata, path = entry.split(b'\t', 1)
            mode, oid, stage = metadata.split()
            if stage != b'0' or mode == b'160000' or changed is not None and path not in changed:
                continue
            refs.append((oid.decode('ascii'), path.decode('utf-8', 'replace')))
    # One bounded Git process avoids thousands of Windows process launches.
    process = subprocess.Popen(['git', '-C', str(root), 'cat-file', '--batch'],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        for oid, path in refs:
            process.stdin.write((oid+'\n').encode('ascii')); process.stdin.flush()
            header = process.stdout.readline().split()
            if len(header) != 3:
                raise ValueError('Git blob unavailable')
            size = int(header[2])
            if header[1] != b'blob' or size > MAX_BYTES:
                remaining = size
                while remaining:
                    chunk = process.stdout.read(min(remaining, 1024*1024))
                    if not chunk: raise ValueError('Incomplete Git object')
                    remaining -= len(chunk)
                if size > MAX_BYTES:
                    findings.append({'file': path, 'rule': 'file-too-large-to-scan', 'blob': oid})
            else:
                data = process.stdout.read(size)
                if len(data) != size: raise ValueError('Incomplete Git blob')
                count += 1
                for name in rules(data, path):
                    findings.append({'file': path, 'rule': name, 'blob': oid})
                name = Path(path).name
                if name == '.env' or name.startswith('.env.') and name != '.env.example' or re.search(r'firebase-adminsdk.*\.json$', path):
                    findings.append({'file': path, 'rule': 'credential-file-in-git', 'blob': oid})
            if process.stdout.read(1) != b'\n': raise ValueError('Invalid Git object boundary')
        process.stdin.close()
        if process.wait(timeout=10): raise ValueError('Git scan failed')
    finally:
        if process.poll() is None: process.kill(); process.wait(timeout=10)
        process.stdout.close()
        if not process.stdin.closed: process.stdin.close()
    return {'scope': 'history' if history else 'staged' if staged else 'index', 'scannedBlobs': count, 'findings': findings}

def scan_worktree(root):
    """Include ignored/untracked credential files, excluding dependencies and data."""
    findings = []
    count = 0
    excluded = {'.git', '.cache', 'node_modules', 'venv', '.venv', '.gradle', 'uploads', 'backups', '.test-tmp', '__pycache__'}
    import os
    for folder, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = [name for name in dirs if name not in excluded and not (Path(folder)/name).is_symlink()]
        for name in names:
            path = Path(folder)/name
            if path.is_symlink():
                continue
            if path.suffix.lower() not in {'.py', '.json', '.js', '.mjs', '.cjs', '.jsx', '.ts', '.kt', '.yml', '.yaml', '.md', '.pem', '.key', '.env', '.txt', '.properties', '.cmd', '.bat'} and name != '.env':
                continue
            if path.stat().st_size > MAX_BYTES:
                findings.append({'file': path.relative_to(root).as_posix(), 'rule': 'file-too-large-to-scan'})
                continue
            data = path.read_bytes()
            count += 1
            for rule in rules(data, path.relative_to(root).as_posix()):
                findings.append({'file': path.relative_to(root).as_posix(), 'rule': rule})
    return {'scope': 'local-files', 'scannedFiles': count, 'findings': findings}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument('--staged', action='store_true')
    scope.add_argument('--history', action='store_true')
    scope.add_argument('--local', action='store_true')
    args = parser.parse_args()
    try:
        report = scan_worktree(ROOT) if args.local else scan_git(ROOT, args.staged, args.history)
        report['limitation'] = 'Known credential signatures only; no cloud key-validity check, entropy audit or PHI certification.'
        print(json.dumps(report, indent=2))
        return 1 if report['findings'] else 0
    except (OSError, ValueError, subprocess.SubprocessError):
        print(json.dumps({'scanAvailable': False, 'message': 'Secret scan failed; review local permissions and Git availability.'}))
        return 2

if __name__ == '__main__':
    raise SystemExit(main())

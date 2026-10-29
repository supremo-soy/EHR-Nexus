"""Inspect clinical evidence without loading pickle models or changing release state."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from clinical_core.validation import release_evidence_issues

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path)
    parser.add_argument('--manifest', required=True, type=Path)
    parser.add_argument('--rules', type=Path, default=Path(__file__).parent / 'models' / 'disease_symptoms.json')
    args = parser.parse_args()
    try:
        issues = release_evidence_issues(*(json.loads(p.read_text(encoding='utf-8')) for p in (args.report, args.manifest, args.rules)))
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        issues = ['Evidence artifacts are missing or malformed']
    print(json.dumps({'evidenceRequirementsMet': not issues, 'issues': issues,
                      'activation': 'unchanged; runtime also checks approval, runtime and artifact hashes'}, indent=2))
    sys.exit(1 if issues else 0)

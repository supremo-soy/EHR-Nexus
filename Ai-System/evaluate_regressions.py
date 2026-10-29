"""Run synthetic regression fixtures offline; exit nonzero on any failed case."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from clinical_core.regression import run_regressions

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset', type=Path, default=Path(__file__).parent / 'evaluation' / 'synthetic_regressions.json')
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    if args.dataset.resolve() == args.output.resolve():
        parser.error('Output must not overwrite the input')
    result = run_regressions(json.loads(args.dataset.read_text(encoding='utf-8')))
    args.output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(f"Synthetic regression cases: {result['counts']['passed']}/{result['counts']['cases']} passed. Not clinical evidence.")
    sys.exit(0 if result['passed'] else 1)

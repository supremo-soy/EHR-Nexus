"""Evaluate an explicitly supplied independent dataset without database access."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from clinical_core.evaluation import evaluate_dataset
from clinical_core.validation import compare_reports

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--baseline', type=Path, help='Optional prior report for this exact dataset')
    parser.add_argument('--remote-url', help='Explicit approved target for deidentified local/remote parity')
    parser.add_argument('--internal-secret-file',type=Path,help='Restricted internal credential file; never an API-key argument')
    args = parser.parse_args()
    if bool(args.remote_url)!=bool(args.internal_secret_file):parser.error('Remote target and restricted secret file must be provided together')
    remote=None
    if args.remote_url:
        from clinical_core.parity import remote_predictor
        remote=remote_predictor(args.remote_url,args.internal_secret_file.read_text(encoding='utf-8').strip())
    result = evaluate_dataset(json.loads(args.dataset.read_text(encoding='utf-8')),remote_predict=remote)
    if args.baseline:
        result['comparison'] = compare_reports(result, json.loads(args.baseline.read_text(encoding='utf-8')))
        from clinical_core.validation import digest
        result['reportHash'] = digest({k:v for k,v in result.items() if k != 'reportHash'})
    if args.output.resolve() == args.dataset.resolve() or (args.baseline and args.output.resolve() == args.baseline.resolve()):
        parser.error('Output must not overwrite the dataset or baseline')
    args.output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print('Offline evidence report written. Clinical release approval remains pending.')

"""Synthetic full-pipeline behavior checks, deliberately ineligible for release approval."""
from .correlator import correlate_diagnostics
from .validation import digest
from .input_validation import ClinicalInputError


def run_regressions(data, predict=correlate_diagnostics):
    if data.get('kind') != 'synthetic-regression' or not data.get('cases'):
        raise ValueError('A non-empty synthetic regression suite is required')
    results, seen, identity = [], set(), None
    for case in data['cases']:
        key = case['id']
        if key in seen:
            raise ValueError('Duplicate regression ID')
        seen.add(key)
        expected = case['expected']
        if not expected or set(expected) - {'abstain', 'findings', 'inputError'}:
            raise ValueError('Unsupported or empty regression expectation')
        failures = []
        try:
            rows = predict(case.get('patient', {}), case.get('history', []), case.get('current', {}))
            for row in rows:
                provenance = row.get('provenance') or {}
                current_identity = {key: provenance.get(key) for key in ('engineVersion','nlpVersion','rankingPolicyHash','ruleSetHash','modelVersion','modelArtifactHashes','mlStatus')}
                if identity is not None and current_identity != identity:
                    failures.append('Pipeline identity changed during regression run')
                identity = current_identity
            if expected.get('inputError'):
                failures.append('Expected input rejection')
            if 'abstain' in expected and (not any(r.get('rankingScore') is not None for r in rows)) != expected['abstain']:
                failures.append('Abstention differs')
            findings = rows[0].get('findingEvidence', [])
            for wanted in expected.get('findings', []):
                if not any(all(f.get(k) == v for k, v in wanted.items()) for f in findings):
                    failures.append('Expected finding interpretation missing')
            if any(r.get('probability') is not None for r in rows):
                failures.append('Uncalibrated probability emitted')
        except ClinicalInputError:
            if not expected.get('inputError'):
                failures.append('Unexpected input rejection')
        except Exception as error:
            # Never persist exception messages that might contain input text.
            failures.append('Pipeline error: ' + type(error).__name__)
        results.append({'id': key, 'passed': not failures, 'failures': failures})
    return {'reportSchemaVersion': 2, 'datasetKind': 'synthetic-regression',
            'datasetHash': digest(data), 'pipelineIdentity': identity, 'releaseStatus': 'not-clinical-evidence',
            'passed': all(r['passed'] for r in results), 'cases': results,
            'counts': {'cases': len(results), 'passed': sum(r['passed'] for r in results)},
            'limitation': 'Software behavior only. No diagnostic accuracy or clinical release approval.'}

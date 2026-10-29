"""Run the consolidated reliability acceptance gate locally, using synthetic data.

No service restart, provider request, cloud migration or clinical-data repair is
part of this command. Results distinguish source verification from rollout.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
STAGES = ('scenarios', 'backend', 'web', 'build', 'lint', 'android', 'firestore')
SCENARIOS = {
    'payment-notification-outage': ['test_financial_delivery.FinancialDeliveryTests.test_delivery_failure_retries_without_touching_payment_and_preserves_read_notices'],
    'payment-recipient-overflow': ['test_financial_delivery.FinancialDeliveryTests.test_payment_records_despite_recipient_overflow_then_delivers_all_active_staff_in_pages'],
    'refund-backlog': ['test_financial_delivery.RefundProgressTests.test_unknown_entries_do_not_starve_a_later_recoverable_refund'],
    'manual-replacement-provenance': ['test_document_backup_boundaries.ManualReplacementProvenance.test_manual_replacement_clears_obsolete_source_and_requires_fresh_approval'],
    'recovery-backup-restore': ['test_document_backup_boundaries.DocumentBackupBoundaries.test_missing_original_backup_is_created_verified_and_explicitly_incomplete'],
    'cleanup-retained-prefix': ['test_worklist_pages.WorklistPageTests.test_cleanup_progresses_past_retained_prefix_and_deleted_anchor'],
    'merged-dashboard-counts': ['test_worklist_pages.WorklistPageTests.test_merge_preserves_counts_and_deduplicates_signed_patients_without_rewriting'],
    'large-worklists': ['test_worklist_pages.WorklistPageTests.test_requests_continue_after_1001_closed_and_filter_scope_is_bound',
                        'test_worklist_pages.WorklistPageTests.test_all_other_worklists_cross_legacy_limit_without_exposing_other_doctor'],
    'connected-document-recovery': ['test_reliability_rollout.ReliabilityRolloutTests.test_generated_manual_recovery_release_then_backup_and_isolated_restore'],
    'merged-direct-and-materialized-reports': ['test_reliability_rollout.ReliabilityRolloutTests.test_real_merge_preserves_direct_projected_dashboard_and_patient_history'],
    'cleanup-attachment-race': ['test_reliability_rollout.ReliabilityRolloutTests.test_cleanup_continuation_rechecks_attachment_race_before_deleting'],
    'connected-financial-recovery': ['test_reliability_rollout.ReliabilityRolloutTests.test_paid_refund_progress_and_notification_retry_share_the_same_records'],
}
SCENARIOS.update({'wide-audit-phase-1': ['test_wide_phase1.WideClinicalContractTests.test_misplaced_facts_are_rejected_before_signing', 'test_wide_phase1.WideClinicalContractTests.test_correct_native_shape_preserves_facts_false_and_unmeasured_values', 'test_wide_phase1.WideClinicalContractTests.test_invalid_optional_metadata_fails_review_and_signing_without_writes', 'test_wide_phase1.WideClinicalContractTests.test_optional_metadata_normalization_is_identical_for_review_and_signing', 'test_wide_phase1.WideClinicalContractTests.test_legacy_invalid_frozen_snapshot_requires_review_and_is_never_rewritten'], 'wide-audit-phase-2': ['test_wide_phase2.WideNotificationTests.test_overflow_cannot_block_requests_booking_followup_or_document_intake', 'test_wide_phase2.WideNotificationTests.test_delivery_page_rollback_and_replay_preserve_read_notices', 'test_wide_phase2.WideNotificationTests.test_account_disabled_after_enqueue_gets_no_late_notice', 'test_wide_phase2.WideNotificationTests.test_failed_job_backs_off_and_does_not_starve_the_next_request', 'test_wide_phase2.WideNotificationTests.test_enqueue_failure_rolls_back_authoritative_creation'], 'wide-audit-phase-3': ['test_wide_phase3.WideIdentityTests.test_merge_cannot_reconcile_sex_without_a_separate_doctor_edit', 'test_wide_phase3.WideIdentityTests.test_merged_queue_preserves_private_draft_and_revision_fence', 'test_wide_phase3.WideIdentityTests.test_merged_draft_collision_is_explicit_and_preserves_both_notes'], 'wide-audit-phase-4': ['test_wide_phase4.WideAmendmentTests.test_signed_addendum_changes_context_and_excludes_unadjudicated_history', 'test_wide_phase4.WideAmendmentTests.test_real_ai_submission_binds_amendment_to_new_task_payload', 'test_wide_phase4.WideAmendmentTests.test_amendment_budget_fails_without_partial_context', 'test_wide_phase4.WideAmendmentTests.test_unsigned_and_unrelated_amendments_never_enter_context'], 'wide-audit-phase-5': ['test_wide_phase5.WideQueueTests.test_current_day_first_then_all_legacy_and_owned_drafts', 'test_wide_phase5.WideQueueTests.test_scope_and_day_changes_reject_old_cursor', 'test_wide_phase5.WideQueueTests.test_merged_draft_collision_on_another_page_stays_blocked'], 'wide-audit-phase-6': ['test_wide_phase6.WideAcceptanceTests.test_inventory_keeps_clinical_truth_and_original_records_unchanged', 'test_wide_phase6.WideAcceptanceTests.test_partial_inventory_cannot_certify_zero_or_a_missing_target']})


def synthetic_environment():
    # Do not inherit merchant, SMTP, Firebase, model or external-file settings.
    keep = {'PATH', 'SYSTEMROOT', 'WINDIR', 'COMSPEC', 'PATHEXT', 'TEMP', 'TMP', 'USERPROFILE',
            'LOCALAPPDATA', 'APPDATA', 'PROGRAMFILES', 'PROGRAMFILES(X86)', 'PROGRAMDATA',
            'USERNAME', 'NUMBER_OF_PROCESSORS', 'PROCESSOR_ARCHITECTURE', 'OS'}
    env = {key: value for key, value in os.environ.items() if key.upper() in keep}
    env.update(APP_ENV='test', GCLOUD_PROJECT='demo-ehr-reliability', CLINICAL_ML_ENABLED='false',
               PAYMENTS_MODE='sandbox', PAYMENTS_SANDBOX_ENABLED='false',
               INTERNAL_AI_SECRET='synthetic-reliability-fixture-secret',
               EHR_TEST_PYTHON=sys.executable, PYTHONIOENCODING='utf-8',
               PYTHONPATH=os.pathsep.join((str(ROOT / 'backend-api/tests'), str(ROOT / 'backend-api'), str(ROOT))),
               CI='true', NO_UPDATE_NOTIFIER='true')
    return env


def source_fingerprints():
    files = {ROOT / 'firestore.indexes.json', ROOT / 'firestore.rules', ROOT / 'START_NEXUS.bat', ROOT / 'security-tests/fixtures/android-order-contract.json', ROOT / 'security-tests/fixtures/android-history-contract.json', ROOT / 'security-tests/fixtures/android-account-contract.json', ROOT / 'security-tests/fixtures/android-doctor-booking-contract.json'}
    for directory, suffixes in (
        ('backend-api/services', {'.py'}), ('backend-api/routes', {'.py'}), ('backend-api/tests', {'.py'}),
        ('backend-api/scripts', {'.py'}), ('backend-api/integration-tests', {'.py'}), ('clinical_core', {'.py', '.json'}), ('frontend-web/src', {'.js', '.jsx', '.css'}),
        ('security-tests', {'.mjs'}), ('android-app/app/src', {'.kt'}),
    ):
        # security-tests/node_modules must never enter the fingerprint inventory.
        base = ROOT / directory
        candidates = base.glob('*') if directory == 'security-tests' else base.rglob('*')
        files.update(path for path in candidates if path.is_file() and path.suffix in suffixes)
    files.update((ROOT/'security-tests/fixtures').glob('android-*-contract.json'))
    files.update((ROOT/'android-app/app/src').rglob('*.xml'))
    return {path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(files)}


def worker(mode, output):
    sys.path[:0] = [str(ROOT / 'backend-api/tests'), str(ROOT / 'backend-api'), str(ROOT)]
    # Bootstrap the existing in-memory Flask fixture without reading local .env
    # pointers. Restore the real loader before tests of that loader are imported.
    with patch('clinical_core.runtime_secrets.load_local_environment'):
        __import__('test_phase1_access')
    class Results(unittest.TextTestResult):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.outcomes = {}
        def addSuccess(self, test):
            super().addSuccess(test)
            self.outcomes[test.id()] = 'passed'
        def addFailure(self, test, err):
            super().addFailure(test, err)
            self.outcomes[test.id()] = 'failed'
        def addError(self, test, err):
            super().addError(test, err)
            self.outcomes[test.id()] = 'error'
        def addSkip(self, test, reason):
            super().addSkip(test, reason)
            self.outcomes[test.id()] = 'skipped'
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromNames(sorted({test for names in SCENARIOS.values() for test in names})) if mode == 'scenarios' else loader.discover(str(ROOT / 'backend-api/tests'))
    result = unittest.TextTestRunner(verbosity=1, resultclass=Results).run(suite)
    record = {'tests': result.testsRun, 'failed': len(result.failures), 'errors': len(result.errors),
              'skipped': len(result.skipped), 'outcomes': result.outcomes,
              'passed': result.wasSuccessful() and result.testsRun > 0 and not result.skipped}
    if mode == 'scenarios':
        record['scenarios'] = {name: all(result.outcomes.get(test) == 'passed' for test in tests) for name, tests in SCENARIOS.items()}
        record['passed'] = record['passed'] and all(record['scenarios'].values())
    (output / (mode + '-results.json')).write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
    return 0 if record['passed'] else 1


def run_stage(name, command, cwd, env, output, timeout=900):
    started = time.monotonic()
    log = output / (name + '.log')
    record = {'status': 'failed', 'log': log.relative_to(ROOT).as_posix()}
    try:
        with log.open('w', encoding='utf-8') as stream:
            child = subprocess.run(command, cwd=cwd, env=env, stdout=stream, stderr=subprocess.STDOUT, timeout=timeout)
        record['exitCode'] = child.returncode
        text = re.sub(r'\x1b\[[0-9;]*[A-Za-z]', '', log.read_text(encoding='utf-8', errors='replace'))
        verified = child.returncode == 0
        if name in ('backend', 'scenarios', 'firestore'):
            evidence = json.loads((output / (name + '-results.json')).read_text(encoding='utf-8'))
            record.update({key: value for key, value in evidence.items() if key != 'outcomes'})
            verified = verified and evidence['passed']
        elif name == 'web':
            count = re.search(r'Tests\s+(\d+) passed', text)
            record['tests'] = int(count.group(1)) if count else 0
            verified = verified and record['tests'] > 0
        elif name == 'build':
            verified = verified and bool(re.search(r'built in', text))
        elif name == 'android':
            reports = list((ROOT / 'android-app/app/build/test-results/testDebugUnitTest').glob('TEST-*.xml'))
            suites = [ET.parse(path).getroot() for path in reports]
            record['tests'] = sum(int(suite.get('tests', '0')) for suite in suites)
            record['failed'] = sum(int(suite.get('failures', '0')) + int(suite.get('errors', '0')) for suite in suites)
            record['skipped'] = sum(int(suite.get('skipped', '0')) for suite in suites)
            record['gradleUpToDateChecksAllowed'] = True
            verified = verified and 'BUILD SUCCESSFUL' in text and record['tests'] > 0 and not record['failed'] and not record['skipped']
        record['status'] = 'passed' if verified else 'failed'
    except subprocess.TimeoutExpired:
        record['error'] = 'Check timed out. Inspect the log; interrupted checks do not pass.'
    except (OSError, ValueError, ET.ParseError):
        record['error'] = 'Runtime, dependency or verification result unavailable. Inspect the stage log.'
    record['durationSeconds'] = round(time.monotonic() - started, 2)
    return record


def make_report(stages, before, after):
    passed = all(stages.get(name, {}).get('status') == 'passed' for name in STAGES)
    return {'schemaVersion': 1, 'generatedAt': datetime.now(timezone.utc).isoformat(),
            'scope': 'wide-audit phases 1-6 and retained reliability acceptance; local synthetic verification',
            'automatedChecksPassed': passed and before == after, 'sourceUnchangedDuringChecks': before == after,
            'sourceSha256': before, 'stages': stages,
            'rolloutComplete': False, 'productionReadiness': 'not_assessed',
            'externalAcceptance': {'providerSandbox': 'not_run', 'deployedFirestoreIndexes': 'not_checked',
                                   'physicalAndroidDevice': 'not_run', 'clinicianAcceptance': 'not_run',
                                   'runningServiceRestart': 'not_performed'},
            'manualReconciliation': [
                'Refunds with unknown submission outcomes still need provider reconciliation; never resend automatically.',
                'Declared missing historical attachment bytes remain incomplete even after successful isolated restore.',
                'Unexplained legacy missing/changed files and unresolved clinical merge differences still block normal operations.',
                'Misplaced historical clinical facts require Doctor review; do not infer or move them automatically.',
                'Malformed frozen prescriptions require clinician correction/reissue, never signed snapshot edits.',
                'Multiple retained private drafts after a merge need Doctor review; never combine or replay them automatically.',
            ]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', choices=('backend', 'scenarios'), help=argparse.SUPPRESS)
    parser.add_argument('--output', type=Path, help='Evidence folder under this workspace .cache directory.')
    args = parser.parse_args(argv)
    output = (args.output or ROOT / '.cache/reliability-phase4' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')).resolve()
    if not output.is_relative_to((ROOT / '.cache').resolve()):
        parser.error('Evidence must remain inside the workspace .cache directory.')
    output.mkdir(parents=True, exist_ok=True)
    if args.worker:
        return worker(args.worker, output)
    stages = {name: {'status': 'not_run'} for name in STAGES}
    before = source_fingerprints()
    def save():
        result = make_report(stages, before, source_fingerprints())
        (output / 'report.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
        return result
    save()
    env = synthetic_environment()
    cached_node = ROOT / '.cache/phase8-node/node.exe'
    node = str(cached_node) if cached_node.is_file() else shutil.which('node') or 'node'
    cached_java = ROOT / '.cache/jdk17/jdk17.0.20_12'
    java_home = cached_java if cached_java.is_dir() else Path(os.environ.get('JAVA_HOME', ''))
    android_env = dict(env, JAVA_HOME=str(java_home), ANDROID_HOME=str(ROOT / '.cache/android-sdk'), GRADLE_USER_HOME=str(ROOT / '.cache/gradle'))
    commands = [
        ('scenarios', [sys.executable, str(Path(__file__).resolve()), '--worker', 'scenarios', '--output', str(output)], ROOT, env),
        ('backend', [sys.executable, str(Path(__file__).resolve()), '--worker', 'backend', '--output', str(output)], ROOT, env),
        ('web', [node, 'node_modules/vitest/vitest.mjs', 'run', '--pool=threads', '--maxWorkers=1', '--reporter=dot'], ROOT / 'security-tests', env),
        ('build', [node, 'node_modules/vite/bin/vite.js', 'build'], ROOT / 'frontend-web', env),
        ('lint', [node, 'node_modules/eslint/bin/eslint.js', 'src/services/worklistPages.js', 'src/services/domains/clinical.js',
                  'src/services/domains/documents.js', 'src/services/domains/scheduling.js', 'src/components/records/RecordRequestQueue.jsx',
                  'src/pages/Consultation.jsx', 'src/pages/Orders.jsx', 'src/utils/clinicalCommands.js'], ROOT / 'frontend-web', env),
        ('android', [str(java_home / 'bin/java.exe'), '-classpath', str(ROOT / 'android-app/gradle/wrapper/gradle-wrapper.jar'),
                     'org.gradle.wrapper.GradleWrapperMain', ':app:testDebugUnitTest', '--offline', '--console=plain', '--no-daemon', '--max-workers=1',
                     '-Pkotlin.incremental=false', '-Pkotlin.compiler.execution.strategy=in-process'], ROOT / 'android-app', android_env),
    ]
    commands.append(('firestore', [sys.executable, str(ROOT / 'backend-api/scripts/check_wide_firestore.py'), '--output', str(output)], ROOT, env))
    for name, command, cwd, stage_env in commands:
        print(name + ': running', flush=True)
        stages[name] = run_stage(name, command, cwd, stage_env, output)
        save()
        print(name + ': ' + stages[name]['status'], flush=True)
    report = save()
    print('Report: ' + str(output / 'report.json'))
    print('Local automated checks: ' + ('passed' if report['automatedChecksPassed'] else 'incomplete or failed'))
    print('Service restart and external acceptance are recorded separately in the rollout runbook.')
    return 0 if report['automatedChecksPassed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

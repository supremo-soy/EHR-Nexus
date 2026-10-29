"""Synthetic release/pilot mechanics only. These fixtures are never release approvals."""
import copy
import importlib.util
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

FOLDER = Path(__file__).resolve().parents[2]/'security-tests/quality'
sys.path.insert(0, str(FOLDER))
spec = importlib.util.spec_from_file_location('phase10_release', FOLDER/'release_acceptance.py')
release = importlib.util.module_from_spec(spec); spec.loader.exec_module(release)
from pilot_acceptance import TASKS, COUNTERS, assess_pilot, pilot_template

NOW = datetime(2026, 10, 17, 12, tzinfo=timezone.utc)
SOURCE = {'sourceHashes': {'synthetic.py': 'a'*64}, 'scope': release.SCOPE}
STAMP = lambda days: (NOW-timedelta(days=days)).isoformat()


def good_pilot(candidate_hash):
    data = pilot_template(candidate_hash)
    data.update(startedAt=STAMP(16), endedAt=STAMP(1))
    data['plan'].update(approvedBy='synthetic-owner', approvedAt=STAMP(17), sampleDesignReviewedBy='synthetic-reviewer',
        sampleSizeRationale='Synthetic mechanics fixture only', minimumTaskAttempts=sum(map(len, TASKS.values())),
        minimumParticipants={role:1 for role in TASKS}, owners={role:'synthetic-owner' for role in TASKS},
        followUpOwner='synthetic-owner', followUpAt=(NOW+timedelta(days=1)).isoformat(),
        rollbackProcedureEvidenceId='operator-training-rollback', trainingEvidenceIds=['operator-training-rollback'],
        scheduledServiceWindows=[{'id':'day-one','start':STAMP(15),'end':(NOW-timedelta(days=15)+timedelta(hours=8)).isoformat()},
                                 {'id':'day-two','start':STAMP(2),'end':(NOW-timedelta(days=2)+timedelta(hours=8)).isoformat()}])
    data['tasks'] = [dict(id=f'task-{i}-{j}', participant=f'participant-{i}', role=role, task=task, at=STAMP(2),
        completed=True, assisted=False, identityConfusion=False, stateMisunderstood=False)
        for i,(role,tasks) in enumerate(TASKS.items()) for j,task in enumerate(tasks)]
    data['availability'] = [dict(windowId=key, healthySeconds=28800, unhealthySeconds=0, unknownSeconds=0,
                                externalObserver='synthetic-external-monitor') for key in ('day-one','day-two')]
    data['counters'] = {key:0 for key in COUNTERS}
    data['review'] = {'reviewedBy':'synthetic-owner','reviewedAt':STAMP(.5),'decision':'accepted-for-local-supervised-scope'}
    return data


def good_packet():
    frozen = {'candidate':SOURCE, 'candidateHash':release.digest(SOURCE), 'frozenAt':STAMP(20),
              'label':'synthetic-test-only', 'preparedBy':'synthetic-engineer', 'gitRevision':'test', 'dirty':False, 'toolRuntime':{}}
    packet = {'schemaVersion':1,'freeze':frozen,'freezeHash':release.digest(frozen), 'evidence':[], 'findings':[],
              'pilot':good_pilot(frozen['candidateHash']), 'scores':{}, 'releaseDecision':{}}
    flags = {
        'reproducible-build':dict(cleanCheckout=True, requiredChecksPassed=True, buildHashes={'synthetic':'a'*64}),
        'independent-security':['authorizationRetested','privacyReviewed'],
        'clinical-workflows':['signingReviewed','calculatorLimitationsAccepted','manualPrescribingReviewed','mlDisabled'],
        'document-review':['representativeSourcesReviewed','fieldSeverityCriteriaMet','manualPatientComparison','noAutomaticVerification'],
        'cross-role':['allFourRolesObserved','failedSaveAndConflictRetested'],
        'accessibility':['humanScreenReaderReviewed','largeTextAndKeyboardReviewed','incompleteAutomatedChecksResolved'],
        'load-and-fault':['approvedVolumeTested','workerAndDependencyFaultsRetested'],
        'sandbox-reconciliation':['actualProviderSandboxReviewed','walletCardRefundAndLateCallbacksReviewed','noLiveCollection'],
        'restore':['databaseAndAttachmentsRestored','identityRecoveryReviewed','recoveryObjectivesApprovedAndMet'],
        'android-devices':['physicalDevicesReviewed','sessionLifecycleReviewed','crossDeviceConflictReviewed'],
        'operator-training-rollback':['ownersAssigned','trainingCompleted','rollbackRehearsed']}
    for gate,roles in release.GATES.items():
        details = flags[gate] if isinstance(flags[gate],dict) else {key:True for key in flags[gate]}
        packet['evidence'].append(dict(id=gate, gate=gate, candidateHash=frozen['candidateHash'], path='.cache/quality/synthetic.json',
            sha256='a'*64, observedAt=STAMP(18), result='passed', details=details,
            review=dict(reviewedBy='synthetic-reviewer', role=roles[0], independent=True, reviewedAt=STAMP(17))))
    for key,gates in release.CATEGORIES.items():
        packet['scores'][key] = dict(score=9,reviewedBy='synthetic-reviewer', independent=True, reviewedAt=STAMP(.25),
            rubricPath='.cache/quality/synthetic-rubric.md',rubricSha256='a'*64,evidenceIds=list(gates))
    packet['releaseDecision'] = dict(decision='approve-local-supervised-scope',approvedBy='synthetic-owner',
                                     approvedAt=NOW.isoformat(),packetHash=release.body_hash(packet))
    return packet


class Phase10AcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.patchers = [patch.object(release,'candidate',return_value=copy.deepcopy(SOURCE)),
            patch.object(release,'evidence_file',return_value=Path('synthetic')),
            patch.object(release,'sha',return_value='a'*64)]
        for item in self.patchers: item.start(); self.addCleanup(item.stop)

    def check_packet(self, packet): return release.assess(packet,NOW)

    def test_complete_synthetic_mechanics_fixture_passes_without_enabling_anything(self):
        result=self.check_packet(good_packet())
        self.assertEqual(result['issues'],[]);self.assertTrue(result['accepted']);self.assertEqual(result['activation'],'unchanged')

    def test_unsigned_template_never_manufactures_scores(self):
        packet=good_packet();packet.update(evidence=[],scores={key:None for key in release.CATEGORIES},releaseDecision={})
        result=self.check_packet(packet)
        self.assertFalse(result['accepted']);self.assertTrue(all(value is None for value in result['scores'].values()))

    def test_changed_source_requires_new_candidate_and_retests(self):
        with patch.object(release,'candidate',return_value={'sourceHashes':{'changed':'b'*64},'scope':release.SCOPE}):
            self.assertIn('Source/configuration/documents changed after freeze; rerun affected checks and rebind evidence',self.check_packet(good_packet())['issues'])

    def test_tampered_freeze_cannot_self_attest(self):
        packet=good_packet();packet['freeze']['label']='changed'
        self.assertFalse(self.check_packet(packet)['accepted'])

    def test_live_money_or_ml_scope_is_never_approved(self):
        for key,value in [('payments','live'),('clinicalML','enabled'),('hosting','deployed')]:
            packet=good_packet();packet['freeze']=copy.deepcopy(packet['freeze']);packet['freeze']['candidate']=copy.deepcopy(SOURCE)
            packet['freeze']['candidate']['scope']=dict(release.SCOPE,**{key:value})
            self.assertFalse(self.check_packet(packet)['accepted'])

    def test_old_or_future_evidence_is_refused(self):
        for stamp in (STAMP(30),(NOW+timedelta(days=1)).isoformat()):
            packet=good_packet();packet['evidence'][0]['observedAt']=stamp
            self.assertFalse(self.check_packet(packet)['accepted'])

    def test_changed_report_hash_or_nonindependent_review_blocks_release(self):
        packet=good_packet();packet['evidence'][0]['sha256']='b'*64
        self.assertFalse(self.check_packet(packet)['accepted'])
        packet=good_packet();packet['evidence'][0]['review']['independent']=False
        self.assertFalse(self.check_packet(packet)['accepted'])

    def test_secretary_cannot_supply_clinical_acceptance(self):
        packet=good_packet();next(x for x in packet['evidence'] if x['gate']=='clinical-workflows')['review']['role']='Secretary'
        self.assertFalse(self.check_packet(packet)['accepted'])

    def test_preparer_cannot_review_their_own_acceptance_or_score(self):
        packet=good_packet();packet['evidence'][0]['review']['reviewedBy']='synthetic-engineer'
        self.assertFalse(self.check_packet(packet)['accepted'])
        packet=good_packet();packet['scores']['security-privacy']['reviewedBy']='synthetic-engineer'
        self.assertIsNone(self.check_packet(packet)['scores']['security-privacy'])

    def test_synthetic_compilation_cannot_replace_physical_device_acceptance(self):
        packet=good_packet();next(x for x in packet['evidence'] if x['gate']=='android-devices')['details']['physicalDevicesReviewed']=False
        self.assertFalse(self.check_packet(packet)['accepted'])

    def test_high_issue_requires_resolved_status_and_accepted_retest(self):
        for status,evidence in [('open','independent-security'),('accepted-risk','independent-security'),('resolved','missing')]:
            packet=good_packet();packet['findings']=[dict(id='issue-a',severity='high',status=status,owner='synthetic-owner',firstObservedAt=STAMP(19),resolvedAt=STAMP(18),retestEvidenceId=evidence)]
            self.assertFalse(self.check_packet(packet)['accepted'])

    def test_old_retest_cannot_close_a_newer_issue(self):
        packet=good_packet();packet['findings']=[dict(id='issue-a',severity='high',status='resolved',owner='synthetic-owner',
            firstObservedAt=STAMP(5),resolvedAt=STAMP(4),retestEvidenceId='independent-security')]
        self.assertFalse(self.check_packet(packet)['accepted'])

    def test_all_categories_remain_independent_of_one_high_ui_score(self):
        packet=good_packet();packet['scores']['security-privacy']['score']=8
        self.assertFalse(self.check_packet(packet)['accepted'])
        packet=good_packet();packet['scores']['frontend-usability']['evidenceIds']=['cross-role']
        self.assertIsNone(self.check_packet(packet)['scores']['frontend-usability'])

    def test_owner_decision_binds_exact_reviewed_packet(self):
        packet=good_packet();packet['pilot']['counters']['supportIncidents']=1
        self.assertFalse(self.check_packet(packet)['accepted'])

    def test_category_rating_must_follow_its_referenced_reviews(self):
        packet=good_packet()
        next(x for x in packet['evidence'] if x['gate']=='independent-security')['review']['reviewedAt']=NOW.isoformat()
        self.assertIsNone(self.check_packet(packet)['scores']['security-privacy'])

    def test_missing_or_malformed_evidence_fails_closed(self):
        for value in (None,{},[],{'freeze':None},good_packet()|{'evidence':[{'id':[]}]},good_packet()|{'findings':[None]}):
            self.assertFalse(self.check_packet(value)['accepted'])

    def test_actual_pilot_cannot_be_short_future_or_synthetic(self):
        for field,value in [('startedAt',STAMP(3)),('endedAt',(NOW+timedelta(days=1)).isoformat()),('mode','synthetic')]:
            data=good_pilot('candidate');data[field]=value
            self.assertFalse(assess_pilot(data,'candidate',NOW)['passed'])

    def test_pilot_requires_all_roles_tasks_and_reviewed_sample_sizes(self):
        data=good_pilot('candidate');data['tasks']=[x for x in data['tasks'] if x['role']!='Patient']
        self.assertFalse(assess_pilot(data,'candidate',NOW)['passed'])
        data=good_pilot('candidate');data['plan']['minimumTaskAttempts']=100
        self.assertFalse(assess_pilot(data,'candidate',NOW)['passed'])

    def test_assisted_completion_and_state_confusion_cannot_pass_as_success(self):
        for key in ('assisted','identityConfusion','stateMisunderstood'):
            data=good_pilot('candidate');data['tasks'][0][key]=True
            self.assertFalse(assess_pilot(data,'candidate',NOW)['passed'])

    def test_unknown_missing_duplicate_or_overlapping_uptime_is_not_healthy(self):
        data=good_pilot('candidate');data['availability'][0].update(healthySeconds=28700,unknownSeconds=100)
        self.assertFalse(assess_pilot(data,'candidate',NOW)['passed'])
        data=good_pilot('candidate');data['availability'].pop()
        self.assertFalse(assess_pilot(data,'candidate',NOW)['passed'])
        data=good_pilot('candidate');data['availability'].append(copy.deepcopy(data['availability'][0]))
        self.assertFalse(assess_pilot(data,'candidate',NOW)['passed'])
        data=good_pilot('candidate');data['plan']['scheduledServiceWindows'][1]['start']=data['plan']['scheduledServiceWindows'][0]['start']
        self.assertFalse(assess_pilot(data,'candidate',NOW)['passed'])

    def test_availability_denominator_is_preapproved_service_hours(self):
        data=good_pilot('candidate');data['availability'][0].update(healthySeconds=28000,unhealthySeconds=800)
        result=assess_pilot(data,'candidate',NOW)
        self.assertEqual(result['metrics']['scheduledServiceSeconds'],57600)
        self.assertAlmostEqual(result['metrics']['availability'],56800/57600)
        self.assertFalse(result['passed'])

    def test_unknown_failure_counters_and_unretested_incidents_block(self):
        data=good_pilot('candidate');data['counters']['failedSaves']=None
        self.assertFalse(assess_pilot(data,'candidate',NOW)['passed'])
        data=good_pilot('candidate');data['incidents']=[dict(id='incident',severity='critical',observedAt=STAMP(5),resolvedAt=None,resolved=False,retestEvidenceId=None)]
        self.assertFalse(assess_pilot(data,'candidate',NOW)['passed'])

    def test_patient_details_are_rejected_by_task_schema(self):
        data=good_pilot('candidate');data['tasks'][0]['patientName']='Must not be collected'
        self.assertFalse(assess_pilot(data,'candidate',NOW)['passed'])

    def test_duplicate_task_outside_window_and_nonboolean_success_are_refused(self):
        for change in ({'id':'task-0-0'}, {'at':STAMP(30)}, {'completed':'true'}):
            data=good_pilot('candidate');data['tasks'][1].update(change)
            self.assertFalse(assess_pilot(data,'candidate',NOW)['passed'])

    def test_rating_nan_and_missing_counter_are_not_zero_or_passing(self):
        packet=good_packet();packet['scores']['security-privacy']['score']=float('nan')
        self.assertFalse(self.check_packet(packet)['accepted'])
        data=good_pilot('candidate');del data['counters']['duplicateAttempts']
        self.assertFalse(assess_pilot(data,'candidate',NOW)['passed'])

    def test_real_report_bytes_are_bound_and_mutations_invalidate_evidence(self):
        self.patchers[1].stop();self.patchers[2].stop()
        root=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory(dir=root/'.cache/quality') as directory:
            path=Path(directory)/'synthetic.json';path.write_text('{"synthetic":true}')
            packet=good_packet()
            for record in packet['evidence']:
                record['path']=path.relative_to(root).as_posix();record['sha256']=release.sha(path)
            for rating in packet['scores'].values():
                rating['rubricPath']=path.relative_to(root).as_posix();rating['rubricSha256']=release.sha(path)
            packet['releaseDecision']['packetHash']=release.body_hash(packet)
            self.assertTrue(self.check_packet(packet)['accepted'])
            path.write_text('{"synthetic":"changed"}')
            self.assertFalse(self.check_packet(packet)['accepted'])

    def test_artifact_paths_cannot_read_keys_uploads_or_escape_workspace(self):
        self.patchers[1].stop()
        for path in ('backend-api/.env','backend-api/firebase-adminsdk.json','backend-api/uploads/patient.pdf',
                     '.cache/quality/../../backend-api/.env','C:/secrets.json','MD FILES/../secret.json'):
            with self.subTest(path=path),self.assertRaises(ValueError): release.evidence_file(path)


if __name__=='__main__': unittest.main()

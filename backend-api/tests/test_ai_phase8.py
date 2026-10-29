"""Synthetic release governance mechanics. No clinical reviewer or accuracy evidence."""
import copy,json,math,unittest
from unittest.mock import Mock,patch
from clinical_core.evaluation import evaluate_dataset
from clinical_core.governance import governance_issues,software_identity,medication_coverage
from clinical_core.validation import release_evidence_issues
from clinical_core.parity import remote_predictor
from clinical_core.risk_scores import calculate_news2_score
from clinical_core.safety import medication_review
from clinical_core.correlator import correlate_diagnostics
import test_ai_phase5 as prior


class Phase8GovernanceTests(unittest.TestCase):
    def fixture(self):return prior.EvaluationTests()

    def test_tuning_leakage_and_cutoff_are_rejected_before_execution(self):
        for mutation in (lambda d:d['dataset'].update(tuningPatientIds=['test']),
                         lambda d:d['dataset'].update(tuningSiteIds=['test-site']),
                         lambda d:d['dataset'].update(tuningEndDate='2027-01-01')):
            data=self.fixture().data();mutation(data);predict=Mock()
            with self.assertRaises(ValueError):evaluate_dataset(data,predict)
            predict.assert_not_called()

    def test_unsupported_cases_require_explicit_abstention(self):
        data=self.fixture().data();data['cases'][0]['caseType']='out-of-scope'
        with self.assertRaises(ValueError):evaluate_dataset(data,self.fixture().predict)

    def test_unsafe_abstention_and_remote_mismatch_are_counted_not_omitted(self):
        data=self.fixture().data();data['cases'][0].update(caseType='missing-input',expectedAbstain=True)
        remote=copy.deepcopy(self.fixture().predict());remote[0]['rankingScore']=None
        report=evaluate_dataset(data,self.fixture().predict,lambda *_:remote)
        self.assertEqual(report['abstentionAssessment']['unsafeRankings'],1)
        self.assertEqual(report['top1AccuracyAllCases'],0)
        self.assertEqual(report['perCondition']['Fixture']['falsePositive'],1)
        self.assertFalse(report['parityAssessment']['passed'])
        self.assertEqual(report['difficultCases'][0]['failure'],'unsafe-ranking')
        self.assertNotIn('PRIVATE FIXTURE TEXT',json.dumps(report))

    def test_probabilities_and_nonfinite_ranking_scores_cannot_pass_evaluation(self):
        for key,value in (('probability',.9),('rankingScore',math.nan),('rankingScore',True)):
            rows=self.fixture().predict();rows[0][key]=value
            with self.assertRaises(ValueError):evaluate_dataset(self.fixture().data(),lambda *_:rows)

    def test_rehashed_review_cannot_ignore_scope_roles_source_or_parity(self):
        fixture=self.fixture();report=fixture.approved_fixture()
        card={**prior.CARD,'clinicalReviewer':'fixture','softwareIdentity':report['softwareIdentity'],'clinicalScope':report['acceptanceCriteria']['clinicalScope']}
        self.assertEqual(release_evidence_issues(report,card,{}),[])
        no_scoring=copy.deepcopy(report);no_scoring['modelExecution']['scoredCases']=0
        self.assertTrue(release_evidence_issues(no_scoring,card,{}))
        for mutate in (lambda r:r['acceptanceReview'].update(reviewerRole='Secretary'),
                       lambda r:r['acceptanceCriteria'].update(approverRole='Administrator'),
                       lambda r:r['softwareIdentity'].update(python='stale-runtime'),
                       lambda r:r['parityAssessment'].update(passed=False),
                       lambda r:r['acceptanceReview']['calculatorReview'].update(limitationsAccepted=False),
                       lambda r:r['acceptanceReview']['medicationReview'].update(reviewerRole='Secretary')):
            changed=copy.deepcopy(report);mutate(changed)
            self.assertTrue(release_evidence_issues(changed,card,{}))

    def test_missing_evidence_and_coverage_inventory_are_explicitly_blocked(self):
        self.assertTrue(governance_issues({},{}))
        coverage=medication_coverage();self.assertFalse(coverage['noConflictMeansSafe'])
        self.assertIsNone(coverage['clinicalApproval']);self.assertIn('dosing',coverage['notValidated'])
        self.assertIn('clinical_core/risk_scores.py',software_identity()['sourceHashes'])

    def test_parity_transport_rejects_plaintext_external_credentials_and_redirects(self):
        for url in ('http://remote.invalid','https://secret@remote.invalid','https://remote.invalid/path','https://remote.invalid?x=1'):
            with self.assertRaises(ValueError):remote_predictor(url,'s'*32)
        call=remote_predictor('http://127.0.0.1:5001','s'*32)
        with patch('clinical_core.parity.build_opener',side_effect=RuntimeError('PRIVATE DATA')):
            with self.assertRaises(ValueError) as error:call({},[],{})
        self.assertNotIn('PRIVATE DATA',str(error.exception))

    def test_known_excluded_populations_abstain_even_with_matching_findings(self):
        for patient in ({'age':12},{'age':True},{'age':math.nan},{'age':45,'isPregnant':True}):
            rows=correlate_diagnostics(patient,[],{'subjective':'Cough and fever.'})
            self.assertTrue(all(row['rankingScore'] is None for row in rows))
            self.assertTrue(rows[0]['coverage']['scopeIssues'])

    def test_news2_invalid_age_and_scale_two_authorization(self):
        normal={'age':45,'isPregnant':False,'rr':16,'spo2':98,'bp':'120/80','hr':70,'temp':37,
                'supplementalOxygen':False,'consciousness':'alert','spo2Scale':1}
        self.assertEqual(calculate_news2_score(normal)['score'],0)
        self.assertIsNone(calculate_news2_score({**normal,'age':math.nan})['score'])
        self.assertIsNone(calculate_news2_score({**normal,'spo2Scale':2})['score'])
        self.assertEqual(calculate_news2_score({**normal,'spo2Scale':2,'spo2':88,'hypercapnicRespiratoryFailure':True,'scale2Authorized':True})['score'],0)

    def test_loaded_model_cannot_score_missing_or_outside_approved_population(self):
        loader=Mock(disease_symptoms={'Fixture':['cough','fever']},model_version='fixture',artifact_hashes={},disabled_reason=None,
                    approved_scope={'minimumAge':40,'maximumAge':79,'allowedSexAtBirth':['male'],'includedConditions':['Fixture']})
        loader.load_models.return_value=True
        for patient in ({'age':35,'ageProvenance':'reported','sexAtBirth':'male','isPregnant':False},
                        {'age':45,'sexAtBirth':'male','isPregnant':False},
                        {'age':45,'ageProvenance':'reported','sexAtBirth':'female','isPregnant':False},
                        {'age':45,'ageProvenance':'reported','sexAtBirth':'male'}):
            with patch('clinical_core.correlator.ModelLoader',return_value=loader):
                rows=correlate_diagnostics(patient,[],{'subjective':'Cough and fever.'})
            self.assertTrue(all('rawModelScore' not in row for row in rows))
            self.assertEqual(rows[0]['provenance']['mlInputStatus'],'not-evaluated-outside-or-incomplete-scope')
        loader.rf_model.predict_proba.assert_not_called()

    def test_unknown_allergy_does_not_become_a_complete_safety_screen(self):
        result=medication_review(['metformin'],[],['unresolved-brand'])
        self.assertEqual(result['unsupportedAllergyEntries'],[1]);self.assertIsNone(result['is_safe'])
        self.assertFalse(medication_review([],[],None)['allergyHistoryProvided'])
        self.assertFalse(medication_review([],[],[])['allergyHistoryProvided'])

    def test_disable_switch_clears_a_cached_model_without_deserializing(self):
        import os
        from clinical_core.model_loader import ModelLoader
        previous=ModelLoader._instance
        try:
            ModelLoader._instance=None;loader=ModelLoader();loader.loaded=True;loader.rf_model=object()
            with patch.dict(os.environ,CLINICAL_ML_ENABLED='false'),patch('joblib.load') as read:
                self.assertFalse(loader.load_models());self.assertIsNone(loader.rf_model);read.assert_not_called()
        finally:ModelLoader._instance=previous

    def test_review_packet_contains_no_approval_or_default_accuracy_threshold(self):
        import importlib.util
        from pathlib import Path
        spec=importlib.util.spec_from_file_location('review_packet',Path(__file__).resolve().parents[2]/'Ai-System/prepare_clinical_review.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        packet=module.packet();self.assertIsNone(packet['clinicalApproval'])
        self.assertEqual(packet['acceptanceCriteria']['criteria'],[])
        self.assertFalse(packet['probabilityClaimsAllowed'])


if __name__=='__main__':unittest.main()

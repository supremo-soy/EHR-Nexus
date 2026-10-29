"""Evaluation mechanics use synthetic fixtures, never clinical approval evidence."""
import copy
import json
import hashlib
import os
import tempfile
from pathlib import Path
import unittest
from unittest.mock import Mock, patch
from clinical_core.model_loader import ModelLoader
from clinical_core import ENGINE_VERSION
from clinical_core.nlp import NLP_VERSION
from clinical_core.evidence_ranking import load_policy
from clinical_core.evaluation import evaluate_dataset
from clinical_core.regression import run_regressions
from clinical_core.validation import digest, assess_criteria, compare_reports, release_evidence_issues
from clinical_core.governance import software_identity

ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = {name:'a'*64 for name in ('disease_rf_model.pkl','encoder_disease.pkl','encoder_gender.pkl')}
CARD = {'modelVersion':'test-only','artifactHashes':ARTIFACTS}


class EvaluationTests(unittest.TestCase):
    def data(self):
        return {'dataset': {'kind':'independent-clinical', 'source':'Synthetic unit fixture, not real evidence',
                'independent':True, 'trainingEndDate':'2025-01-01', 'trainingPatientIds':['train'],
                'trainingSiteIds':['train-site'], 'tuningPatientIds':[], 'tuningSiteIds':[], 'tuningEndDate':'2025-01-01', 'outcomeReviewer':'test', 'provenanceReviewedBy':'test'},
                'cases':[{'patientKey':'test', 'siteKey':'test-site', 'indexDate':'2026-01-01',
                    'outcomeReviewed':True, 'caseType':'in-scope','expectedAbstain':False, 'confirmedDiagnosis':'Fixture', 'current':{'subjective':'PRIVATE FIXTURE TEXT'}}]}

    def predict(self, *_):
        return [{'condition':'Consider: Fixture', 'rankingScore':2, 'rawModelScore':.7, 'provenance':{'mlInputStatus':'eligible-for-recorded-scope',
            'engineVersion':ENGINE_VERSION, 'nlpVersion':NLP_VERSION,
            'rankingPolicyHash':load_policy()['hash'], 'ruleSetHash':digest({}),
            'modelVersion':'test-only', 'mlStatus':'available', 'modelArtifactHashes':ARTIFACTS,
            'softwareIdentityHash':digest(software_identity())}}]

    def report(self):
        return evaluate_dataset(self.data(), self.predict)

    def approved_fixture(self):
        from clinical_core.governance import software_identity,CASE_TYPES
        data=self.data();base=data['cases'][0];data['cases']=[]
        for index,kind in enumerate(sorted(CASE_TYPES)):
            case=copy.deepcopy(base);case.update(patientKey='fixture-'+str(index),caseType=kind,expectedAbstain=kind in ('missing-input','out-of-scope','negation'))
            case['current']['fixtureAbstain']=case['expectedAbstain'];data['cases'].append(case)
        def predict(patient,history,current):
            rows=self.predict()
            if current.get('fixtureAbstain'):
                rows[0].update(condition='Insufficient evidence',rankingScore=None);rows[0].pop('rawModelScore',None)
                rows[0]['provenance']['mlInputStatus']='not-evaluated-outside-or-incomplete-scope'
            return rows
        report=evaluate_dataset(data,predict,remote_predict=predict)
        report['datasetReview'].update(lawfulUseReviewedBy='fixture',deidentificationReviewedBy='fixture',sampleSizeRationale='unit fixture only')
        report['acceptanceCriteria']={'approvedBy':'fixture', 'approvedAt':'2026-01-01T00:00:00+00:00',
            'intendedUse':'test', 'targetPopulation':'test', 'approverRole':'physician', 'clinicalScope':{'minimumAge':16,'maximumAge':120,'allowedSexAtBirth':['male','female'],'pregnancyAllowed':False,'includedConditions':['Fixture'],'excludedPopulations':['fixture'],'unsupportedInputs':['fixture'],'escalationBoundaries':'fixture','acceptableErrorHarms':'fixture'},
            'criteria':[{'metric':['counts','cases'],'operator':'>=','value':1}]+[{'metric':['perCondition','Fixture',m],'operator':'>=','value':0} for m in ('support','precision','recall')]}
        report['evaluatedAt']='2026-02-01T00:00:00+00:00'
        report['criteriaAssessment']=assess_criteria(report, report['acceptanceCriteria'])
        report['reviewDecision']='approved-for-intended-use'
        report['reviewedBy']='fixture'
        report['reviewRationale']='Unit test only'
        self.sign_fixture(report)
        return report

    def sign_fixture(self, report):
        body={k:v for k,v in report.items() if k not in ('reportHash','acceptanceReview','reviewDecision','reviewedBy','reviewRationale')}
        report['reportHash']=digest(body)
        report['acceptanceReview']={'reportHash':report['reportHash'], 'reviewedAt':'2026-03-01T00:00:00+00:00',
            'decision':'approved-for-intended-use', 'monitoringPlan':'fixture', 'rollbackPlan':'fixture',
            'reviewer':'fixture','reviewerRole':'physician','evidenceMode':'independently-reviewed',
            **{key:{'reviewer':'fixture','reviewerRole':'physician','referenceCaseReportHash':'a'*64,'limitationsAccepted':True,'softwareIdentity':report['softwareIdentity']} for key in ('calculatorReview','medicationReview')}}

    def test_metrics_identity_privacy_and_hash(self):
        report=self.report()
        self.assertEqual(report['top1AccuracyAllCases'],1)
        self.assertEqual(report['counts']['errors'],0)
        self.assertEqual(report['datasetHash'],digest(self.data()))
        self.assertNotIn('PRIVATE FIXTURE TEXT',json.dumps(report))
        self.assertEqual(report['reportHash'],digest({k:v for k,v in report.items() if k!='reportHash'}))
        self.assertFalse(report['criteriaAssessment']['passed'])

    def test_all_partitions_validated_before_predicting(self):
        data=self.data();data['cases'].append(copy.deepcopy(data['cases'][0]))
        predict=Mock()
        with self.assertRaises(ValueError): evaluate_dataset(data,predict)
        predict.assert_not_called()

    def test_invalid_or_changing_pipeline_cannot_yield_success_report(self):
        with self.assertRaises(ValueError): evaluate_dataset(self.data(),lambda *_:[])
        data=self.data();second=copy.deepcopy(data['cases'][0]);second['patientKey']='second';data['cases'].append(second)
        rows=self.predict();changed=copy.deepcopy(rows);changed[0]['provenance']['ruleSetHash']='changed'
        with self.assertRaises(ValueError): evaluate_dataset(data,Mock(side_effect=[rows,changed]))
        with self.assertRaises(RuntimeError): evaluate_dataset(self.data(),Mock(side_effect=RuntimeError('fixture')))

    def test_criteria_missing_metrics_nan_and_empty_fail_closed(self):
        self.assertFalse(assess_criteria({}, {'criteria':[]})['passed'])
        criterion={'metric':['coverage'],'operator':'>=','value':.5}
        self.assertFalse(assess_criteria({}, {'criteria':[criterion]})['passed'])
        criterion['value']=float('nan')
        with self.assertRaises(ValueError): assess_criteria({}, {'criteria':[criterion]})

    def test_comparison_requires_same_dataset(self):
        first=self.report();second=copy.deepcopy(first);second['coverage']=.5
        self.assertEqual(compare_reports(second,first)['deltas']['coverage'],-.5)
        second['datasetHash']='changed'
        with self.assertRaises(ValueError): compare_reports(second,first)

    def test_evidence_binding_rejects_synthetic_stale_disabled_and_tampered(self):
        report=self.approved_fixture();card={**CARD,'softwareIdentity':report['softwareIdentity'],'clinicalReviewer':'fixture','clinicalScope':report['acceptanceCriteria']['clinicalScope']}
        self.assertEqual(release_evidence_issues(report,card,{}),[])
        for mutation in (
            lambda r:r.update(datasetKind='synthetic-regression'),
            lambda r:r['pipelineIdentity'].update(mlStatus='disabled'),
            lambda r:r['pipelineIdentity'].update(rankingPolicyHash='stale'),
            lambda r:r['pipelineIdentity'].update(ruleSetHash='stale'),
            lambda r:r['counts'].update(cases=99),
            lambda r:r['acceptanceCriteria'].update(approvedAt='2027-01-01T00:00:00+00:00'),
            lambda r:r['datasetReview'].update(outcomeReviewer=None),
        ):
            changed=copy.deepcopy(report);mutation(changed)
            self.assertTrue(release_evidence_issues(changed,card,{}))

    def test_forged_criteria_pass_is_recomputed(self):
        report=self.approved_fixture()
        report['acceptanceCriteria']['criteria'][0]['value']=100
        self.sign_fixture(report)
        self.assertTrue(release_evidence_issues(report,CARD,{}))

    def test_loader_checks_evaluation_before_unpickling(self):
        import sklearn
        old=ModelLoader._instance
        with tempfile.TemporaryDirectory(dir=ROOT/'backend-api'/'.test-tmp') as directory, patch.dict(os.environ,CLINICAL_MODEL_DIR=directory,CLINICAL_ML_ENABLED="true"), patch('joblib.load',return_value=object()) as unpickle:
            try:
                root=Path(directory)
                artifact_hashes={}
                for name in ARTIFACTS:
                    content=b'Synthetic bytes; never deserialize'
                    (root/name).write_bytes(content)
                    artifact_hashes[name]=hashlib.sha256(content).hexdigest()
                (root/'disease_symptoms.json').write_text('{}',encoding='utf-8')
                artifact_hashes['disease_symptoms.json']=hashlib.sha256(b'{}').hexdigest()
                report=self.approved_fixture()
                report['pipelineIdentity']['modelArtifactHashes']={k:artifact_hashes[k] for k in ARTIFACTS}
                report['datasetKind']='synthetic-regression'
                self.sign_fixture(report)
                evidence=json.dumps(report).encode()
                (root/'evidence.json').write_bytes(evidence)
                artifact_hashes['evidence.json']=hashlib.sha256(evidence).hexdigest()
                card={**CARD,'status':'approved','engineVersion':ENGINE_VERSION,'rankingPolicyHash':load_policy()['hash'],
                    'sklearnVersion':sklearn.__version__,'clinicalReviewer':'fixture','approvedAt':'2026-03-01',
                    'softwareIdentity':report['softwareIdentity'],'clinicalScope':report['acceptanceCriteria']['clinicalScope'],
                    'independentEvaluation':'evidence.json','evaluationScope':'complete-hybrid-pipeline','artifactHashes':artifact_hashes}
                (root/'release_manifest.json').write_text(json.dumps(card),encoding='utf-8')
                ModelLoader._instance=None
                self.assertFalse(ModelLoader().load_models())
                unpickle.assert_not_called()
                # Fully matching test evidence reaches only the mocked deserializer.
                report['datasetKind']='independent-clinical';self.sign_fixture(report)
                card['referenceReports']={}
                for kind in ('calculatorReview','medicationReview'):
                    name=kind+'.json';content=json.dumps({'status':'clinically-reviewed','reviewer':'fixture','reviewerRole':'physician','softwareIdentity':report['softwareIdentity'],'cases':1,'failed':0,'references':['synthetic unit fixture only']}).encode()
                    (root/name).write_bytes(content);card['referenceReports'][kind]=name
                    card['artifactHashes'][name]=hashlib.sha256(content).hexdigest()
                    report['acceptanceReview'][kind]['referenceCaseReportHash']=hashlib.sha256(content).hexdigest()
                evidence=json.dumps(report).encode();(root/'evidence.json').write_bytes(evidence)
                card['artifactHashes']['evidence.json']=hashlib.sha256(evidence).hexdigest()
                (root/'release_manifest.json').write_text(json.dumps(card),encoding='utf-8')
                self.assertTrue(ModelLoader().load_models())
                self.assertEqual(unpickle.call_count,3)
                # Reference evidence cannot be replaced under an existing manifest.
                (root/'calculatorReview.json').write_text('{}')
                ModelLoader._instance=None
                self.assertFalse(ModelLoader().load_models())
                self.assertEqual(unpickle.call_count,3)
            finally:
                ModelLoader._instance=old

    def test_checked_in_synthetic_suite(self):
        data=json.loads((ROOT/'Ai-System/evaluation/synthetic_regressions.json').read_text())
        report=run_regressions(data)
        self.assertTrue(report['passed'],report)
        self.assertEqual(report['releaseStatus'],'not-clinical-evidence')

    def test_regression_failure_does_not_leak_exception_text(self):
        suite={'kind':'synthetic-regression','cases':[{'id':'error','expected':{'abstain':True}}]}
        report=run_regressions(suite,Mock(side_effect=RuntimeError('PRIVATE INPUT')))
        self.assertFalse(report['passed'])
        self.assertNotIn('PRIVATE INPUT',json.dumps(report))
        suite['cases'].append(suite['cases'][0])
        with self.assertRaises(ValueError): run_regressions(suite)


if __name__=='__main__': unittest.main()

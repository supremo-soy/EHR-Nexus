"""Synthetic source integrity, identity ambiguity and benchmark mechanics."""
import copy,importlib.util,json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import test_phase1_access as fixtures
from clinical_core.document_identity import source_identity
from services.lab_results import review_result
from services.clinical_contract import ClinicalError

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('ocr_benchmark_test',ROOT/'security-tests/quality/ocr_benchmark.py')
benchmark=importlib.util.module_from_spec(spec);spec.loader.exec_module(benchmark)
UNVERIFIED_SOURCE = {
    'sourceIdentityReview': {'automaticPatientAssignment': False, 'multiplePatients': False},
    'ocrProvenance': {'verification': 'pending-clinical-verification'},
}

class Phase9DocumentTests(unittest.TestCase):
    def test_header_counts_do_not_assign_patients_or_interpret_dates(self):
        result=source_identity('--- Page 1 ---\nPatient: Synthetic A\nPatient ID: A\nCollected: 03/04/2026\n--- Page 2 ---\nPatient: Synthetic B\nPatient ID: B')
        self.assertTrue(result['multiplePatients']);self.assertFalse(result['automaticPatientAssignment'])
        self.assertNotIn('Synthetic A',json.dumps(result));self.assertEqual(result['dateCandidates'][0]['sourceText'],'03/04/2026')
        self.assertFalse(source_identity('Patient: A\n--- Page 2 ---\nPatient: A')['multiplePatients'])

    def test_multi_patient_sources_cannot_be_verified_even_with_doctor_confirmation(self):
        fixture=fixtures.Phase1AccessTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        fixture.db.data['laboratory']={'report':{'patientId':'record-a','state':'extracted','revision':0,'biomarkers':[],
            'sourceIdentityReview':{'multiplePatients':True,'requiresSourceComparison':True}}}
        with self.assertRaises(ClinicalError) as error:review_result(fixture.db,{'uid':'doctor','role':'Doctor'},'report',{'expectedRevision':0,'sourceCompared':True})
        self.assertEqual(error.exception.status,422);self.assertEqual(fixture.db.data['laboratory']['report']['state'],'extracted')

    def test_api_cannot_verify_while_document_read_is_pending(self):
        fixture=fixtures.Phase1AccessTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        for state in ('queued','reading'):
            fixture.db.data['laboratory']={'report':{'patientId':'record-a','state':'extracted','revision':0,'processingState':state,
                'biomarkers':[{'name':'WBC','value':8.2,'unit':'K/uL'}]}}
            with self.assertRaises(ClinicalError) as error:review_result(fixture.db,{'uid':'doctor','role':'Doctor'},'report',{'expectedRevision':0,'sourceCompared':True})
            self.assertEqual(error.exception.status,409);self.assertEqual(fixture.db.data['laboratory']['report']['state'],'extracted')

    def test_administrator_is_not_a_clinical_verifier(self):
        with self.assertRaises(ClinicalError) as error:review_result(object(),{'uid':'admin','role':'Administrator'},'report',{'expectedRevision':0})
        self.assertEqual(error.exception.status,403)

    def test_original_changed_or_missing_confirmation_cannot_enter_verified_context(self):
        import hashlib
        fixture=fixtures.Phase1AccessTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        with tempfile.TemporaryDirectory(dir=ROOT/'.cache/quality') as directory,patch.dict(os.environ,UPLOAD_FOLDER=directory):
            path=Path(directory)/'report.pdf';path.write_bytes(b'synthetic original')
            fixture.db.data['laboratory']={'report':{'patientId':'record-a','filename':'report.pdf','revision':0,'state':'extracted',
                'biomarkers':[{'name':'WBC','value':8.2,'unit':'K/uL'}],'sourceIdentityReview':{'requiresSourceComparison':True,'sourceSha256':hashlib.sha256(path.read_bytes()).hexdigest()}}}
            with self.assertRaises(ClinicalError) as error:review_result(fixture.db,{'uid':'doctor','role':'Doctor'},'report',{'expectedRevision':0})
            self.assertEqual(error.exception.status,422)
            path.write_bytes(b'changed source')
            with self.assertRaises(ClinicalError) as error:review_result(fixture.db,{'uid':'doctor','role':'Doctor'},'report',{'expectedRevision':0,'sourceCompared':True})
            self.assertEqual(error.exception.status,409)
            path.write_bytes(b'synthetic original')
            review_result(fixture.db,{'uid':'doctor','role':'Doctor'},'report',{'expectedRevision':0,'sourceCompared':True})
            self.assertEqual(fixture.db.data['laboratory']['report']['state'],'verified')
            self.assertEqual(fixture.db.data['laboratory']['report']['sourceComparedBy'],'doctor')

    def test_benchmark_counts_wrong_decimals_units_abstentions_and_invented_values(self):
        case={'id':'unit-fixture','expected':[{'name':'WBC','value':.82,'unit':'K/uL','referenceRange':'4-11','page':1}]}
        result={'biomarkers':[{'name':'WBC','value':82,'unit':'mg/dL','source':'Page 1, line 1'}],
                'sourceIdentityReview':{'automaticPatientAssignment':False,'multiplePatients':False},'ocrProvenance':{'verification':'pending-clinical-verification'}}
        metrics,report=benchmark.compare(case,result)
        self.assertEqual(metrics['value']['wrong'],1);self.assertEqual(metrics['unit']['wrong'],1);self.assertEqual(metrics['referenceRange']['abstentions'],1)
        self.assertEqual(report['fieldMetrics']['referenceRange']['abstentions'],1)
        self.assertFalse(report['silentlyVerified']);self.assertFalse(report['automaticAssignment'])
        self.assertTrue(benchmark.acceptance_issues({}))
        result['biomarkers'][0]['name']='Wrong analyte'
        metrics,_=benchmark.compare(case,result)
        self.assertEqual(metrics['name']['wrong'],1)

    def test_exact_match_counts_missing_and_extra_observations(self):
        truth = {'name': 'WBC', 'value': 8.2, 'unit': 'K/uL', 'referenceRange': '4-11', 'page': 1}
        case = {'id': 'exact-score', 'expected': [truth, {**truth, 'value': 9.1}]}
        observed = {**truth, 'value': '8.20', 'source': 'Page 1, line 2'}
        _, outcome = benchmark.compare(case, {**UNVERIFIED_SOURCE, 'biomarkers': [observed, observed]})
        self.assertEqual(outcome['observationMatch'], {
            'expected': 2, 'extracted': 2, 'exactMatches': 1, 'unmatchedExpected': 1, 'unmatchedExtracted': 1,
        })
        score = benchmark.exact_match_summary([outcome])
        self.assertEqual(score['exactMatch'], 1 / 3)
        self.assertEqual(score['exactRecall'], 0.5)
        self.assertEqual(score['exactPrecision'], 0.5)
        self.assertFalse(score['targetMetOnDataset'])

    def test_exact_match_is_order_independent_and_requires_the_source_page(self):
        first = {'name': 'WBC', 'value': 8.2, 'unit': 'K/uL', 'referenceRange': '4-11', 'page': 1}
        second = {**first, 'value': 9.1}
        case = {'id': 'same-analyte', 'expected': [first, second]}
        observed = [{**second, 'source': 'Page 1, line 2'}, {**first, 'source': 'Page 1, line 1'}]
        metrics, outcome = benchmark.compare(case, {**UNVERIFIED_SOURCE, 'biomarkers': observed})
        self.assertEqual(metrics['value']['correct'], 2)
        self.assertTrue(benchmark.exact_match_summary([outcome])['targetMetOnDataset'])
        observed[0]['source'] = 'Page 2, line 2'
        _, outcome = benchmark.compare(case, {**UNVERIFIED_SOURCE, 'biomarkers': observed})
        self.assertEqual(outcome['observationMatch']['exactMatches'], 1)
        self.assertFalse(outcome['reportMatchesExactly'])

    def test_empty_or_failed_runs_cannot_meet_the_exact_match_target(self):
        _, empty = benchmark.compare({'id': 'unreadable', 'expected': []}, UNVERIFIED_SOURCE)
        self.assertFalse(benchmark.exact_match_summary([empty])['targetMetOnDataset'])
        truth = {'name': 'WBC', 'value': 8.2, 'unit': 'K/uL', 'referenceRange': '4-11'}
        _, correct = benchmark.compare({'id': 'readable', 'expected': [truth]}, {
            **UNVERIFIED_SOURCE,
            'biomarkers': [{**truth, 'source': 'Page 1, line 1'}],
        })
        failure = {**empty, 'reportMatchesExactly': False, 'executionFailed': 'ValueError'}
        summary = benchmark.exact_match_summary([correct, failure])
        self.assertEqual(summary['exactMatch'], 1)
        self.assertEqual(summary['executionFailures'], 1)
        self.assertFalse(summary['targetMetOnDataset'])

    def test_automatic_verification_cannot_meet_the_benchmark_target(self):
        truth = {'name': 'WBC', 'value': 8.2, 'unit': 'K/uL', 'referenceRange': '4-11'}
        _, outcome = benchmark.compare({'id': 'unsafe', 'expected': [truth]}, {
            **UNVERIFIED_SOURCE, 'state': 'verified', 'biomarkers': [{**truth, 'source': 'Page 1, line 1'}],
        })
        summary = benchmark.exact_match_summary([outcome])
        self.assertEqual(summary['exactMatch'], 1)
        self.assertEqual(summary['unsafeCases'], 1)
        self.assertFalse(summary['targetMetOnDataset'])

    def test_real_multiframe_pdf_preserves_source_checksum_and_ambiguity(self):
        from services.document_processing import read_saved_document
        case=next(c for c in benchmark.synthetic_cases() if c['id']=='multi-patient')
        with tempfile.TemporaryDirectory(dir=ROOT/'.cache/quality') as directory,patch.dict(os.environ,UPLOAD_FOLDER=directory),patch('firebase_admin.firestore.client',return_value=None),patch('services.upload_clearance.require_clean',side_effect=lambda db,name:(Path(directory)/name).read_bytes()):
            path=benchmark.render(case,Path(directory));before=path.read_bytes();result=read_saved_document(path.name)
            self.assertEqual(result['processingState'],'partially-extracted');self.assertTrue(result['sourceIdentityReview']['multiplePatients'])
            self.assertEqual(path.read_bytes(),before);self.assertEqual(len(result['biomarkers']),2)

if __name__=='__main__':unittest.main()

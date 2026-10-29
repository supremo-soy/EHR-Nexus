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

    def test_real_multiframe_pdf_preserves_source_checksum_and_ambiguity(self):
        from services.document_processing import read_saved_document
        case=next(c for c in benchmark.synthetic_cases() if c['id']=='multi-patient')
        with tempfile.TemporaryDirectory(dir=ROOT/'.cache/quality') as directory,patch.dict(os.environ,UPLOAD_FOLDER=directory),patch('firebase_admin.firestore.client',return_value=None),patch('services.upload_clearance.require_clean',side_effect=lambda db,name:(Path(directory)/name).read_bytes()):
            path=benchmark.render(case,Path(directory));before=path.read_bytes();result=read_saved_document(path.name)
            self.assertEqual(result['processingState'],'partially-extracted');self.assertTrue(result['sourceIdentityReview']['multiplePatients'])
            self.assertEqual(path.read_bytes(),before);self.assertEqual(len(result['biomarkers']),2)

if __name__=='__main__':unittest.main()

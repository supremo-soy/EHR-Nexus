"""Synthetic native diagnostics/source review and task-recovery contracts."""
import copy
import hashlib
import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
import test_phase1_access as fixture
from test_ai_phase34 import SyntheticLoader
from clinical_core.correlator import correlate_diagnostics

class AndroidDiagnosticContracts(unittest.TestCase):
    call=fixture.Phase1AccessTests.call
    def setUp(self):
        fixture.Phase1AccessTests.setUp(self)
        for target in ('routes.finding_reviews.atomic','services.document_processing.atomic'):
            p=patch(target,side_effect=fixture.memory_atomic);p.start();self.addCleanup(p.stop)
        p=patch('clinical_core.correlator.ModelLoader',return_value=SyntheticLoader());p.start();self.addCleanup(p.stop)
        p=patch.dict(os.environ,UPLOAD_FOLDER=self.directory.name);p.start();self.addCleanup(p.stop)
        self.contract=json.loads((Path(__file__).resolve().parents[2]/'security-tests/fixtures/android-diagnostic-contract.json').read_text(encoding='utf-8'))
    def analysis(self,complete=True):
        response=self.call('doctor-a','post','/ai/correlate',json=self.contract['analysis'])
        self.assertEqual(response.status_code,202,response.json);key=response.json['taskId']
        if complete:
            args=self.db.data['task_payloads'][key]['args']
            self.db.data['tasks'][key].update(status='SUCCESS',result=correlate_diagnostics(args['0'],args['1'],args['2']))
        return key
    def context(self,key,actor='doctor-a',current=None):
        return self.call(actor,'post','/ai/tasks/'+key+'/context-status',json={'current':current or self.contract['analysis']['current']})
    def source(self):
        row=copy.deepcopy(self.contract['source']);row.pop('id');row.pop('sourceCollection')
        raw=fixture.pdf_bytes();path=Path(self.directory.name)/row['filename'];path.write_bytes(raw)
        row['sourceIdentityReview']['sourceSha256']=hashlib.sha256(raw).hexdigest()
        self.db.data['laboratory']={'native-source':row}
        self.db.data.setdefault('uploaded_files',{})[row['filename']]={'state':'linked','ownerId':'doctor-a','patientId':'record-a','scanState':'clean'}
        return row
    def test_known_pending_task_is_recovered_without_another_submission(self):
        key=self.analysis(False);body={'patientId':'record-a','analysisRequestId':self.contract['analysis']['analysisRequestId']}
        count=len(self.db.data['tasks'])
        for _ in range(3):
            result=self.call('doctor-a','post','/ai/analysis-requests/status',json=body)
            self.assertEqual(result.status_code,200,result.json);self.assertEqual(result.json['taskId'],key)
            self.assertEqual(self.call('doctor-a','get','/tasks/'+key).json['status'],'PENDING')
        self.assertEqual(len(self.db.data['tasks']),count)
        self.assertEqual(self.call('doctor-a','post','/ai/correlate',json=self.contract['analysis']).json['taskId'],key)
        self.assertEqual(self.call('doctor-b','post','/ai/analysis-requests/status',json=body).json['state'],'unconfirmed')
        self.assertEqual(self.call('patient-a','post','/ai/analysis-requests/status',json=body).status_code,403)
    def test_context_check_is_current_then_invalidates_changed_inputs_and_signed_amendments(self):
        key=self.analysis();status=self.context(key)
        self.assertEqual(status.status_code,200,status.json);self.assertTrue(status.json['contextCurrent']);self.assertTrue(status.json['engineCurrent'])
        changed={**self.contract['analysis']['current'],'subjective':'Changed source notes'}
        self.assertFalse(self.context(key,current=changed).json['contextCurrent'])
        self.db.data['consultations']['signed-source']={'patientId':'record-a','doctorId':'doctor-a','status':'Finalized','soap':{'subjective':'Synthetic historical cough'}}
        self.db.data['consultations/signed-source/addenda']={'amendment':{'text':'Synthetic historical correction','authorId':'doctor-a','signedAt':datetime.now(timezone.utc)}}
        self.assertFalse(self.context(key).json['contextCurrent'])
        self.assertEqual(self.context(key,'doctor-b').status_code,403)
        self.assertEqual(self.context(key,'patient-a').status_code,403)
    def test_verified_source_changes_invalidate_previous_context_and_unverified_drafts_do_not_enter_it(self):
        self.source();key=self.analysis();self.assertTrue(self.context(key).json['contextCurrent'])
        args=self.db.data['task_payloads'][key]['args'];self.assertEqual(args['2']['clinicalContext']['laboratories'],[])
        row=self.db.data['laboratory']['native-source'];row.update(state='verified',revision=3,observationVerificationState='verified')
        self.assertFalse(self.context(key).json['contextCurrent'])
    def test_expired_missing_payload_and_old_engine_are_never_current_review_sources(self):
        key=self.analysis();self.db.data['tasks'][key]['result'][0]['provenance']['engineVersion']='old-engine'
        self.assertFalse(self.context(key).json['engineCurrent'])
        self.db.data['tasks'][key]['expiresAt']=datetime.now(timezone.utc)-timedelta(seconds=1)
        self.assertEqual(self.context(key).status_code,409)
        self.db.data['tasks'][key]['expiresAt']=datetime.now(timezone.utc)+timedelta(days=1);self.db.data['task_payloads'].pop(key)
        self.assertEqual(self.context(key).status_code,409)
    def correction(self,key):
        prediction=self.db.data['tasks'][key]['result'][0];finding=prediction['findingEvidence'][0]
        return {'findingId':finding['findingId'],'contextHash':prediction['contextHash'],'corrected':{'assertion':'uncertain','temporality':'current','experiencer':'patient'},'reason':'Synthetic source interpretation correction','requestId':'synthetic-native-correction','expectedInputFingerprint':self.context(key).json['inputFingerprint']}
    def test_finding_correction_is_exact_idempotent_and_stale_context_is_blocked(self):
        key=self.analysis();body=self.correction(key);path='/ai/tasks/'+key+'/finding-reviews'
        first=self.call('doctor-a','post',path,json=body);self.assertEqual(first.status_code,201,first.json)
        self.db.data['patients']['record-a']['isPregnant']=False
        self.assertEqual(self.call('doctor-a','post',path,json=body).json,first.json)
        self.assertEqual(len(self.db.data['ai_finding_reviews']),1)
        self.assertEqual(self.call('doctor-a','post',path,json={**body,'requestId':'different-correction-key'}).status_code,409)
        self.assertEqual(self.call('doctor-a','post',path,json={**body,'reason':'Changed correction content'}).status_code,409)
    def test_feedback_replay_is_one_record_even_after_chart_change_and_outcome_review_never_trains(self):
        key=self.analysis();prediction=self.db.data['tasks'][key]['result'][0]
        body={'patientId':'record-a','condition':prediction['condition'],'action':'accepted','notes':'Synthetic clinician feedback rationale','requestId':'synthetic-native-feedback',
              'metadata':{'taskId':key,'predictionId':prediction['predictionId']},'expectedInputFingerprint':self.context(key).json['inputFingerprint']}
        response=self.call('doctor-a','post','/ai/feedback',json=body);self.assertEqual(response.status_code,201,response.json)
        self.db.data['patients']['record-a']['isPregnant']=False
        self.assertEqual(self.call('doctor-a','post','/ai/feedback',json=body).json['id'],response.json['id'])
        self.assertEqual(len(self.db.data['ai_feedback_logs']),3) # two preexisting synthetic records plus this request
        self.assertEqual(self.call('doctor-a','post','/ai/feedback',json={**body,'notes':'Changed feedback content'}).status_code,409)
        self.assertEqual(self.call('doctor-a','post','/ai/feedback',json={**body,'requestId':'new-feedback-key'}).status_code,409)
        path='/ai/feedback/'+response.json['id']+'/review'
        review={'outcome':'Synthetic observed outcome','reason':'Synthetic clinician outcome review','expectedReviewStatus':'pending-clinician-review'}
        self.assertEqual(self.call('doctor-a','post',path,json=review).status_code,200)
        self.assertEqual(self.call('doctor-a','post',path,json=review).status_code,409)
        self.assertFalse(self.db.data['ai_feedback_logs'][response.json['id']]['trainingEligible'])
        listing=self.call('doctor-a','get','/ai/feedback').json['feedback']
        self.assertTrue(all('requestFingerprint' not in row for row in listing))
    def test_manual_correction_preserves_source_metadata_and_verification_requires_fresh_revision(self):
        row=self.source();path='/laboratory/native-source/review';observation=self.contract['correctedObservation']
        old_task=self.analysis()
        original=self.call('doctor-a','get',row['fileUrl'].removeprefix('/api/v1'))
        self.assertEqual(original.status_code,200);self.assertTrue(original.data.startswith(b'%PDF-'))
        body={'expectedRevision':2,'state':'extracted','biomarkers':[observation],'notes':'Synthetic manual correction','ocrProvenance':{'source':'native-manual-review','originalProvenance':row['ocrProvenance']}}
        saved=self.call('doctor-a','post',path,json=body);self.assertEqual(saved.status_code,200,saved.json)
        self.assertEqual(saved.json['lab']['biomarkers'][0]['source'],observation['source']);self.assertEqual(saved.json['lab']['observationVerificationState'],'unverified')
        self.assertEqual(self.call('doctor-a','post',path,json={**body,'state':'verified','sourceCompared':True}).status_code,409)
        verified=self.call('doctor-a','post',path,json={**body,'expectedRevision':3,'state':'verified','sourceCompared':True});self.assertEqual(verified.status_code,200,verified.json)
        self.assertEqual(verified.json['lab']['reviewedBy'],'doctor-a');self.assertEqual(verified.json['lab']['sourceComparedBy'],'doctor-a')
        self.assertEqual(self.call('doctor-a','post',path,json={**body,'expectedRevision':4}).status_code,409)
        self.assertFalse(self.context(old_task).json['contextCurrent'])
        fresh=self.call('doctor-a','post','/ai/correlate',json={**self.contract['analysis'],'analysisRequestId':'synthetic-after-source-verification'})
        self.assertEqual(fresh.status_code,202,fresh.json)
        labs=self.db.data['task_payloads'][fresh.json['taskId']]['args']['2']['clinicalContext']['laboratories']
        self.assertEqual(labs[0]['biomarkers'][0]['value'],'8.3');self.assertEqual(labs[0]['biomarkers'][0]['source'],{'page':1,'line':3})
        self.assertEqual(labs[0]['reviewedBy'],'doctor-a')
    def test_changed_checksum_and_multiple_patient_sources_cannot_be_verified(self):
        row=self.source();body={'expectedRevision':2,'state':'verified','sourceCompared':True,'biomarkers':row['biomarkers']};path='/laboratory/native-source/review'
        (Path(self.directory.name)/row['filename']).write_bytes(b'changed source')
        self.assertEqual(self.call('doctor-a','post',path,json=body).status_code,409)
        self.db.data['laboratory']['native-source']['sourceIdentityReview']['multiplePatients']=True
        self.assertEqual(self.call('doctor-a','post',path,json=body).status_code,422)
        self.assertEqual(self.db.data['laboratory']['native-source']['state'],'extracted')
    def test_document_review_and_retry_reading_never_verify_observations(self):
        self.source();path='/laboratory/native-source'
        response=self.call('doctor-a','post',path+'/document-review',json={'action':'reviewed','expectedRevision':2})
        self.assertEqual(response.status_code,200,response.json);self.assertEqual(response.json['lab']['observationVerificationState'],'unverified')
        response=self.call('doctor-a','post',path+'/retry-reading',json={'expectedRevision':3});self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(response.json['lab']['processingState'],'queued');self.assertEqual(response.json['lab']['processingGeneration'],4)
        self.assertEqual(self.call('doctor-a','post',path+'/retry-reading',json={'expectedRevision':3}).status_code,409)
        self.assertEqual(self.call('doctor-a','post',path+'/review',json={'expectedRevision':4,'state':'verified','sourceCompared':True}).status_code,409)
        self.assertEqual(self.call('doctor-a','post',path+'/intake',json={'expectedRevision':4,'confirmedPatient':True,'confirmedReadable':True}).status_code,403)
        self.assertEqual(self.call('patient-a','post',path+'/document-review',json={'action':'reviewed','expectedRevision':4}).status_code,403)
    def test_replacement_request_and_patient_role_do_not_promote_extracted_values(self):
        self.source();path='/laboratory/native-source'
        response=self.call('doctor-a','post',path+'/document-review',json={'action':'replacement-requested','reason':'Synthetic separate patient source requested','expectedRevision':2})
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(self.call('doctor-a','post',path+'/review',json={'expectedRevision':3,'state':'verified','sourceCompared':True}).status_code,409)
        self.assertEqual(self.call('patient-a','get',path).json['lab']['biomarkers'],[])
        self.assertEqual(self.call('patient-a','post',path+'/review',json={'expectedRevision':3,'state':'verified'}).status_code,403)
    def test_changed_context_same_submission_key_cannot_create_another_task(self):
        key=self.analysis(False);count=len(self.db.data['tasks']);changed=copy.deepcopy(self.contract['analysis']);changed['current']['subjective']='Changed notes'
        response=self.call('doctor-a','post','/ai/correlate',json=changed);self.assertEqual(response.status_code,409,response.json)
        self.assertEqual(len(self.db.data['tasks']),count);self.assertEqual(self.db.data['tasks'][key]['status'],'PENDING')

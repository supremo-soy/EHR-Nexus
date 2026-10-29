"""Synthetic Android/web draft and signing contracts; no real clinical records or providers."""
import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch
import test_phase2_workflows as workflows
import test_phase1_access as fixture

class AndroidWorkspaceContracts(unittest.TestCase):
    def setUp(self):
        workflows.Phase2WorkflowTests.setUp(self)
        isolated=patch('routes.orders.atomic',side_effect=fixture.memory_atomic)
        isolated.start();self.addCleanup(isolated.stop)
    call=workflows.Phase2WorkflowTests.call
    def fixture(self):
        return json.loads((Path(__file__).resolve().parents[2]/'security-tests/fixtures/android-workspace-contract.json').read_text(encoding='utf-8'))
    def native_command(self):
        value=self.fixture();draft=value['draft']
        command={'idempotencyKey':'synthetic-native-signing-key','patientId':'record-a','soap':{k:draft[k] for k in ('subjective','objective','assessment','plan')},
                 'finalDiagnosis':draft['finalDiagnosis'],'patientUpdate':value['patientUpdate'],'medications':value['medications'],'labs':value['labs'],
                 'followUp':{'date':draft['followUpDate'],'time':draft['followUpTime'],'durationMinutes':30}}
        review=self.call('doctor-a','post','/ai/medication-check',json={'patientId':'record-a','new_medications':command['medications'],'patientUpdate':command['patientUpdate']})
        self.assertEqual(review.status_code,200,review.json)
        command['medicationReview']={'fingerprint':review.json['fingerprint'],'coverageAcknowledged':True,'unknownAllergiesAcknowledged':False,'overrideConflictIds':[], 'reason':'Synthetic coverage and regimen reviewed'}
        return command
    def sign(self):
        command=self.native_command();response=self.call('doctor-a','post','/consultations/complete',json=command)
        self.assertEqual(response.status_code,200,response.json)
        return command,response.json['completion']
    def test_draft_interoperability_retains_unknown_null_false_and_version_conflicts(self):
        form=self.fixture()['draft'];form['futureClinicalFact']={'recorded':False,'unknown':None}
        path='/patients/record-a/draft'
        first=self.call('doctor-a','put',path,json={'formData':form,'expectedRevision':0});self.assertEqual(first.status_code,200,first.json)
        loaded=self.call('doctor-a','get',path).json;self.assertEqual(loaded['draft']['formData'],form)
        edited=copy.deepcopy(form);edited['plan']='Synthetic edited plan'
        self.assertEqual(self.call('doctor-a','put',path,json={'formData':edited,'expectedRevision':1}).status_code,200)
        self.assertEqual(self.call('doctor-a','put',path,json={'formData':form,'expectedRevision':1}).status_code,409)
        self.assertEqual(self.call('doctor-a','delete',path+'?expectedRevision=1').status_code,409)
        self.assertEqual(self.call('doctor-a','get',path).json['draft']['formData'],edited)
        self.assertIsNone(self.call('doctor-b','get',path).json['draft'])
        self.assertEqual(self.call('patient-a','get',path).status_code,403)
    def test_unknown_receipt_is_read_only_and_never_invents_failure_or_success(self):
        command=self.native_command();before=copy.deepcopy(self.db.data)
        response=self.call('doctor-a','post','/consultations/completion-status',json={'command':command})
        self.assertEqual(response.status_code,200,response.json);self.assertEqual(response.json['state'],'unconfirmed');self.assertIsNone(response.json['completion'])
        for name in ('consultations','orders','appointments','encounter_commands'):
            self.assertEqual(self.db.data.get(name),before.get(name))
    def test_exact_signing_receipt_replay_and_scoped_recovery_preserve_regimen(self):
        command,outcome=self.sign();path='/consultations/completion-status'
        response=self.call('doctor-a','post',path,json={'command':command});self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(response.json['state'],'confirmed');self.assertEqual(response.json['completion'],outcome)
        replay=self.call('doctor-a','post','/consultations/complete',json=command);self.assertEqual(replay.json['completion'],outcome)
        changed={**command,'finalDiagnosis':'Changed diagnosis'}
        self.assertEqual(self.call('doctor-a','post',path,json={'command':changed}).status_code,409)
        self.assertEqual(self.call('doctor-b','post',path,json={'command':command}).json['state'],'unconfirmed')
        self.assertEqual(self.call('patient-a','post',path,json={'command':command}).status_code,403)
        row=self.db.data['consultations'][outcome['consultationId']]
        self.assertEqual(row['clinicalSnapshot']['isPregnant'],None)
        self.assertIs(row['clinicalSnapshot']['vitals']['supplementalOxygen'],False)
        self.assertEqual(self.db.data['patients']['record-a']['cardiovascularInputs']['hasDiabetes'],None)
        rx=self.db.data['orders'][outcome['consultationId']+'-rx'];self.assertEqual(rx['medications'],command['medications'])
        self.assertEqual(len([key for key in self.db.data['appointments'] if key.endswith('-followup')]),1)
    def test_receipt_with_broken_signed_link_needs_review(self):
        command,outcome=self.sign();self.db.data['consultations'][outcome['consultationId']]['doctorId']='doctor-b'
        self.assertEqual(self.call('doctor-a','post','/consultations/completion-status',json={'command':command}).status_code,409)
    def test_invalid_clinical_input_cannot_partially_sign(self):
        command=self.native_command();command['patientUpdate']['vitals']['hr']=True
        before=copy.deepcopy(self.db.data)
        self.assertEqual(self.call('doctor-a','post','/consultations/complete',json=command).status_code,400)
        for name in ('consultations','orders','appointments','encounter_commands'):self.assertEqual(self.db.data.get(name),before.get(name))
    def test_order_reader_role_scope_and_revision_conflicts(self):
        _,outcome=self.sign();order=outcome['consultationId']+'-lab-0';path='/orders/'+order
        for actor,code in [('doctor-a',200),('doctor-b',403),('patient-a',200),('patient-b',403)]:self.assertEqual(self.call(actor,'get',path).status_code,code,actor)
        self.assertEqual(self.call('doctor-a','get',path).json['order']['revision'],0)
        self.assertEqual(self.call('doctor-a','put',path,json={'status':'processing','expectedRevision':0}).status_code,200)
        self.assertEqual(self.call('doctor-a','put',path,json={'status':'cancelled','expectedRevision':0}).status_code,409)
        self.assertEqual(self.call('doctor-a','get',path).json['order']['status'],'processing')
    def test_native_pdf_generation_and_binary_read_keep_frozen_snapshot(self):
        command,outcome=self.sign();order=outcome['consultationId']+'-rx';path='/orders/'+order
        from routes.pdf_generator import generate_prescription_pdf
        with patch('routes.pdf_generator.generate_prescription_pdf',wraps=generate_prescription_pdf):
            response=self.call('doctor-a','post',path+'/document')
        self.assertEqual(response.status_code,200,response.json)
        saved=self.call('doctor-a','get',path).json['order'];self.assertEqual(saved['documentStatus'],'ready')
        self.assertEqual(saved['medications'],command['medications'])
        binary=self.call('doctor-a','get',saved['pdfUrl'].removeprefix('/api/v1'))
        self.assertEqual(binary.status_code,200);self.assertTrue(binary.data.startswith(b'%PDF-'));self.assertIn('no-store',binary.headers['Cache-Control'])
        self.assertEqual(self.call('patient-a','get',saved['pdfUrl'].removeprefix('/api/v1')).status_code,200)
        self.assertEqual(self.call('patient-b','get',saved['pdfUrl'].removeprefix('/api/v1')).status_code,403)
        self.assertEqual(self.call('doctor-a','put',path,json={'status':'cancelled','expectedRevision':0}).status_code,409)
    def test_addendum_recovery_retains_original_and_author(self):
        _,outcome=self.sign();key=outcome['consultationId'];original=copy.deepcopy(self.db.data['consultations'][key]['soap'])
        body={'text':'Synthetic signed correction','idempotencyKey':'synthetic-addendum-key'};path='/consultations/'+key+'/addenda'
        first=self.call('doctor-a','post',path,json=body);self.assertEqual(first.status_code,201)
        self.assertEqual(self.call('doctor-a','post',path,json=body).json['id'],first.json['id'])
        detail=self.call('doctor-a','get','/consultations/record/'+key).json['consultation'];self.assertEqual(detail['soap'],original)
        self.assertEqual(detail['addenda'][0]['authorId'],'doctor-a');self.assertTrue(detail['addenda'][0]['signedAt'])
        self.assertEqual(self.call('doctor-a','post',path,json={**body,'text':'Different content'}).status_code,409)
        self.assertEqual(self.call('doctor-b','post',path,json=body).status_code,403)
    def test_malformed_receipt_request_does_not_expose_records(self):
        for body in ({},{'command':None},{'command':{}},{'command':{'idempotencyKey':'x'*129}},{'command':{'idempotencyKey':'synthetic-key','soap':{'subjective':'x'*(256*1024)}}}):
            self.assertEqual(self.call('doctor-a','post','/consultations/completion-status',json=body).status_code,400)

"""Synthetic assigned-review boundaries and invitation recovery; no provider IO."""
import copy,hashlib,json,time,unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
import test_phase1_access as access
import test_request_extras as extras
import test_security_hardening_phase23 as invitation_fixture


class AndroidDoctorReviewTests(unittest.TestCase):
    setUp=access.Phase1AccessTests.setUp
    call=access.Phase1AccessTests.call
    create=extras.RequestExtrasTests.create
    source=extras.RequestExtrasTests.source
    action=extras.RequestExtrasTests.action
    draft=extras.RequestExtrasTests.draft

    def review(self,actor='doctor-a'):
        return self.call(actor,'get',self.path+'/doctor-review')

    def command(self):
        body=self.review().json
        return {'expectedRevision':body['request']['revision'],'expectedDraftDigest':body['request']['draftDigest'],
                'expectedProfileFingerprint':body['profileFingerprint'],'statement':'Synthetic exact clinician statement','signedAcknowledged':True}

    def test_review_is_assigned_doctor_only_with_current_source_and_profile_fingerprint(self):
        row=self.draft();before=copy.deepcopy(self.db.data['requests'][self.key])
        response=self.review();self.assertEqual(response.status_code,200,response.json)
        self.assertTrue(response.json['sourceCurrent']);self.assertTrue(response.json['canGenerateFinal'])
        self.assertEqual(response.json['request']['draftDigest'],row['draftDigest'])
        self.assertEqual(len(response.json['profileFingerprint']),64)
        self.assertNotIn('signatureUrl',response.json['signer'])
        self.assertEqual(self.db.data['requests'][self.key],before)
        for actor in ('doctor-b','secretary','patient-a','patient-b','admin'):
            self.assertEqual(self.review(actor).status_code,403,actor)

    def test_exact_draft_bytes_are_private_and_changed_original_is_blocked(self):
        row=self.draft();path=self.path+'/doctor-document?version=draft'
        response=self.call('doctor-a','get',path)
        try:self.assertEqual(response.status_code,200);self.assertTrue(response.data.startswith(b'%PDF'));self.assertEqual(response.headers['Cache-Control'],'no-store')
        finally:response.close()
        self.assertEqual(self.call('doctor-b','get',path).status_code,403)
        self.assertEqual(self.call('patient-a','get',path).status_code,403)
        self.assertEqual(self.call('doctor-a','get',self.path+'/doctor-document?version=other').status_code,400)
        (Path(self.directory.name)/row['draftFileUrl'].split('/')[-1]).write_bytes(b'%PDF changed bytes')
        self.assertEqual(self.call('doctor-a','get',path).status_code,409)

    def test_native_signing_is_bound_to_reviewed_draft_and_profile_then_replay_is_rejected(self):
        self.draft();command=self.command();result=self.call('doctor-a','post',self.path+'/finalize-draft',json=command)
        self.assertEqual(result.status_code,200,result.json);self.assertEqual(result.json['request']['status'],'Approved')
        files=set(self.db.data['uploaded_files'])
        self.assertEqual(self.call('doctor-a','post',self.path+'/finalize-draft',json=command).status_code,409)
        self.assertEqual(set(self.db.data['uploaded_files']),files)
        response=self.call('doctor-a','get',self.path+'/doctor-document?version=final')
        try:self.assertEqual(response.status_code,200)
        finally:response.close()
        self.assertEqual(self.action('release','doctor-a').status_code,403)

    def test_stale_draft_or_profile_is_rejected_before_rendering_a_final(self):
        self.draft();command=self.command();files=set(self.db.data['uploaded_files'])
        for change in ({'expectedDraftDigest':'0'*64},{'expectedProfileFingerprint':'0'*64},{'expectedRevision':0}):
            self.assertEqual(self.call('doctor-a','post',self.path+'/finalize-draft',json={**command,**change}).status_code,409)
        self.assertEqual(set(self.db.data['uploaded_files']),files)
        self.db.data['users']['doctor-a']['prcNumber']='CHANGED-LICENSE'
        self.assertEqual(self.call('doctor-a','post',self.path+'/finalize-draft',json=command).status_code,409)

    def test_changed_source_cannot_generate_or_approve_and_returns_remain_available(self):
        self.draft();command=self.command();self.db.data['consultations']['signed']['revision']=2
        body=self.review().json;self.assertFalse(body['sourceCurrent']);self.assertFalse(body['canGenerateFinal'])
        self.assertEqual(self.call('doctor-a','post',self.path+'/finalize-draft',json=command).status_code,409)
        returned=self.call('doctor-a','post',self.path+'/actions',json={'action':'return','expectedRevision':2,'expectedDraftDigest':command['expectedDraftDigest'],'reason':'Source changed; prepare again'})
        self.assertEqual(returned.status_code,200,returned.json);self.assertEqual(returned.json['request']['status'],'Processing')

    def test_return_rechecks_exact_prepared_digest_even_when_revision_is_unchanged(self):
        self.draft();row=self.review().json['request']
        command={'action':'return','expectedRevision':row['revision'],'expectedDraftDigest':'0'*64,'reason':'Synthetic correction'}
        self.assertEqual(self.call('doctor-a','post',self.path+'/actions',json=command).status_code,409)
        command['expectedDraftDigest']=row['draftDigest']
        self.assertEqual(self.call('doctor-a','post',self.path+'/actions',json=command).status_code,200)

    def test_manual_signed_pdf_approval_keeps_native_draft_and_profile_guards(self):
        self.draft();review=self.review().json;row=review['request']
        (Path(self.directory.name)/'native-signed.pdf').write_bytes(b'%PDF synthetic signed final')
        self.db.data['uploaded_files']['native-signed.pdf']={'ownerId':'doctor-a','state':'unattached'}
        command={'action':'approve','expectedRevision':row['revision'],'expectedDraftDigest':'0'*64,'profileFingerprint':review['profileFingerprint'],
                 'fileUrl':'/api/v1/upload/native-signed.pdf','signedAcknowledged':True}
        self.assertEqual(self.call('doctor-a','post',self.path+'/actions',json=command).status_code,409)
        command['expectedDraftDigest']=row['draftDigest'];command['profileFingerprint']='0'*64
        self.assertEqual(self.call('doctor-a','post',self.path+'/actions',json=command).status_code,409)
        command['profileFingerprint']=review['profileFingerprint']
        result=self.call('doctor-a','post',self.path+'/actions',json=command)
        self.assertEqual(result.status_code,200,result.json);self.assertEqual(result.json['request']['status'],'Approved')
        self.assertEqual(result.json['request']['approval']['fileDigest'],hashlib.sha256(b'%PDF synthetic signed final').hexdigest())

    def test_final_download_requires_matching_approval_and_security_clearance(self):
        from services.clinical_contract import ClinicalError
        self.draft();self.assertEqual(self.call('doctor-a','post',self.path+'/finalize-draft',json=self.command()).status_code,200)
        path=self.path+'/doctor-document?version=final'
        with patch('services.upload_clearance.require_clean',side_effect=ClinicalError('Quarantined',423)):
            self.assertEqual(self.call('doctor-a','get',path).status_code,423)
        self.db.data['requests'][self.key]['approval']['fileDigest']='0'*64
        self.assertEqual(self.call('doctor-a','get',path).status_code,409)

    def test_assigned_doctor_decline_is_versioned_and_retains_patient_visible_reason(self):
        self.draft();row=self.review().json['request'];command={'action':'decline','expectedRevision':row['revision'],'expectedDraftDigest':row['draftDigest'],'reason':'Synthetic request cannot be certified'}
        self.assertEqual(self.call('doctor-b','post',self.path+'/actions',json=command).status_code,403)
        self.assertEqual(self.call('doctor-a','post',self.path+'/actions',json={**command,'expectedDraftDigest':'0'*64}).status_code,409)
        self.assertEqual(self.call('doctor-a','post',self.path+'/actions',json=command).json['request']['status'],'Declined')
        patient=self.call('patient-a','get',self.path).json['request'];self.assertEqual(patient['declineReason'],command['reason']);self.assertNotIn('draftFileUrl',patient)

    def test_queue_only_returns_current_doctors_assignments_and_native_cannot_prepare(self):
        self.draft();self.db.data['requests']['other-doctor']={**self.db.data['requests'][self.key],'assignedDoctorId':'doctor-b'}
        result=self.call('doctor-a','get','/requests/?paging=cursor&pageSize=50')
        self.assertEqual(result.status_code,200,result.json);self.assertEqual([r['id'] for r in result.json['items']],[self.key])
        self.assertEqual(self.call('doctor-a','post',self.path+'/draft',json={'expectedRevision':2}).status_code,403)
        self.db.data['requests'][self.key]['assignedDoctorId']='doctor-b'
        self.assertEqual(self.review().status_code,403)


class AndroidClinicInvitationTests(unittest.TestCase):
    def setUp(self):
        self.base=invitation_fixture.SecurityPhase23Tests();self.base.setUp();self.addCleanup(self.base.doCleanups)
        self.db=self.base.db
    def call(self,*args,**kwargs):return self.base.fixture.call(*args,**kwargs)

    def test_lost_create_response_is_recovered_by_exact_owner_key_without_mail_replay(self):
        contract=json.loads((Path(__file__).resolve().parents[2]/'security-tests/fixtures/android-clinic-management-contract.json').read_text(encoding='utf-8'))
        self.base.body=contract['invitation']
        row=self.base.create().json['data'];identity=hashlib.sha256(json.dumps(['doctor-a',self.base.body['idempotencyKey']],sort_keys=True).encode()).hexdigest()
        self.assertEqual(identity,contract['invitationId'])
        self.assertEqual(hashlib.sha256(json.dumps([contract['unicodeOwner'],self.base.body['idempotencyKey']],sort_keys=True).encode()).hexdigest(),contract['unicodeInvitationId'])
        self.assertEqual(row['id'],identity);sent=self.base.mocks[-1].call_count
        for _ in range(2):
            read=self.call('doctor-a','get','/doctors/secretary-invitations/'+identity)
            self.assertEqual(read.status_code,200,read.json);self.assertEqual(read.json['data']['id'],identity)
            self.assertNotIn('tokenHash',read.json['data']);self.assertNotIn('uid',read.json['data'])
        self.assertEqual(self.base.mocks[-1].call_count,sent)
        self.assertEqual(self.base.create().json['data']['id'],identity);self.assertEqual(self.base.mocks[-1].call_count,sent)
        self.assertEqual(self.call('doctor-b','get','/doctors/secretary-invitations/'+identity).status_code,403)
        self.assertEqual(self.call('patient-a','get','/doctors/secretary-invitations/'+identity).status_code,403)

    def test_native_readiness_includes_actual_clinics_and_mail_configuration(self):
        self.db.data['users']['doctor-a']['affiliations']=[{'name':'Synthetic Clinic A'},{'name':'Synthetic Clinic B'}]
        response=self.call('doctor-a','get','/doctors/secretary-invitations')
        self.assertEqual(response.status_code,200,response.json);self.assertEqual(response.json['clinics'],['Synthetic Clinic A','Synthetic Clinic B']);self.assertTrue(response.json['emailConfigured'])
        from services.clinical_contract import ClinicalError
        with patch('services.invitation_mail.configuration',side_effect=ClinicalError('Unavailable',503)):
            self.assertFalse(self.call('doctor-a','get','/doctors/secretary-invitations').json['emailConfigured'])

    def test_expiry_and_cancel_state_are_authoritative_and_stale_actions_fail(self):
        row=self.base.create().json['data'];key=row['id'];path='/doctors/secretary-invitations/'+key
        self.db.data['secretary_invitations'][key]['expiresAt']-=timedelta(days=3)
        self.assertEqual(self.call('doctor-a','get',path).json['data']['state'],'expired')
        response=self.call('doctor-a','post',path+'/actions',json={'action':'revoke','expectedRevision':row['revision']})
        self.assertEqual(response.status_code,200,response.json);self.assertEqual(self.call('doctor-a','get',path).json['data']['state'],'revoked')
        self.assertEqual(self.call('doctor-a','post',path+'/actions',json={'action':'resend','expectedRevision':row['revision']}).status_code,409)

    def test_sensitive_actions_challenge_old_signin_before_mutation(self):
        row=self.base.create().json['data'];before=copy.deepcopy(self.db.data['secretary_invitations'][row['id']])
        self.base.fixture.auth_time=int(time.time())-600
        access.Phase1AccessTests.seed_session(self.base.fixture,'doctor-a',force=True)
        response=self.call('doctor-a','post','/doctors/secretary-invitations/'+row['id']+'/actions',json={'action':'revoke','expectedRevision':row['revision']})
        self.assertEqual(response.status_code,428,response.json);self.assertEqual(self.db.data['secretary_invitations'][row['id']],before)

"""Roadmap Phase 5 boundaries; synthetic identities and no provider/network IO."""
import io
import time
import zipfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
import test_phase1_access as fixtures
from services.upload_safety import safe_document
from services.audit_events import AuditedTransaction
from services.clinical_contract import ClinicalError
from utils import auth

class SecurityBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.Phase1AccessTests();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.db=self.fixture.db
    def call(self,role,method,path,**options):return self.fixture.call(role,method,path,**options)
    def identity(self,uid,stamp):
        if type(stamp) is int:self.fixture.seed_session(uid,stamp,force=True)
        return patch.object(auth,'verify_token',return_value={'uid':uid,'auth_time':stamp})

    def test_old_missing_and_future_sign_in_cannot_start_privileged_writes(self):
        from routes import admin
        for stamp in (None,int(time.time())-301,int(time.time())+60):
            with self.subTest(stamp=stamp),self.identity('admin',stamp),patch.object(admin.firebase_auth,'create_user') as create:
                result=self.call('admin','post','/admin/users',json={'email':'not-sent@example.test'})
                self.assertEqual(result.status_code,401 if stamp is None or stamp>time.time()+10 else 428);create.assert_not_called()
        self.assertFalse(self.db.data.get('account_operations'))

    def test_unauthorized_roles_do_not_receive_a_privilege_upgrade_challenge(self):
        for actor in ('patient-a','secretary','doctor-a','hcw','disabled'):
            with self.subTest(actor=actor),self.identity(actor,int(time.time())-1000):
                self.assertEqual(self.call(actor,'post','/admin/users',json={}).status_code,403)

    def test_refund_recovery_requires_recent_staff_sign_in_before_provider_io(self):
        with self.identity('secretary',int(time.time())-301),patch('services.paymongo_checkout.get_refund') as provider:
            for path,body in [('/payments/refunds/guessed/retry',{}),('/payments/refunds/guessed/refresh',{'providerRefundId':'recovery'})]:
                self.assertEqual(self.call('secretary','post',path,json=body).status_code,428)
            provider.assert_not_called()

    def test_revoked_token_is_denied_even_when_the_session_header_is_omitted(self):
        stamp=int(time.time());self.db.data['users']['doctor-a']['revokedWebAuthTimes']=[stamp]
        with self.identity('doctor-a',stamp):self.assertEqual(self.call('doctor-a','get','/profile').status_code,401)
        with self.identity('doctor-a',stamp+1):self.assertEqual(self.call('doctor-a','get','/profile').status_code,200)

    def test_cross_patient_and_retired_role_matrix(self):
        self.db.data['appointments']['foreign']={'patientId':'record-b','status':'pending'}
        paths=['/consultations/record-b','/patients/record-b','/payments/appointments/foreign','/ai/tasks/a']
        for actor in ('patient-a','hcw','disabled'):
            for path in paths:
                with self.subTest(actor=actor,path=path):self.assertIn(self.call(actor,'get',path).status_code,(403,404))

    def test_audit_exports_re_read_server_records_neutralize_formulas_and_are_audited(self):
        self.db.data['users']['doctor-a']['name']='=HYPERLINK("bad")'
        self.db.data['auditLogs']={'one':{'actorId':'doctor-a','role':'Doctor','action':'\ufeff=bad','resource':'orders/synthetic','details':'private content must not export'}}
        result=self.call('admin','post','/admin/audit-exports',json={'ids':['one']})
        self.assertEqual(result.status_code,200,result.json)
        self.assertIn("'=HYPERLINK",result.json['csv']);self.assertIn("'\ufeff=bad",result.json['csv'])
        self.assertNotIn('private content',result.json['csv'])
        self.assertTrue(any(row.get('action')=='AUDIT_EXPORT' for row in self.db.data['auditLogs'].values()))
        with self.identity('admin',int(time.time())-400):self.assertEqual(self.call('admin','post','/admin/audit-exports',json={'ids':['one']}).status_code,428)

    def test_patient_cannot_download_an_unreleased_clinic_document(self):
        name='held.pdf';(Path(self.fixture.directory.name)/name).write_bytes(fixtures.pdf_bytes())
        self.db.data['requests']={'held':{'patientId':'record-a','status':'Approved','fileUrl':'/api/v1/upload/'+name}}
        self.assertEqual(self.call('patient-a','get','/upload/'+name).status_code,403)
        self.db.data['requests']['held']['status']='Released'
        result=self.call('patient-a','get','/upload/'+name);self.assertEqual(result.status_code,200);result.close()

    def test_upload_spoof_and_active_pdf_are_rejected_before_storage(self):
        import fitz
        with fitz.open(stream=fixtures.pdf_bytes(),filetype='pdf') as doc:
            doc.xref_set_key(doc.pdf_catalog(),'OpenAction','<< /S /JavaScript /JS (app.alert\\(1\\)) >>')
            active=doc.tobytes()
        for raw,name in [(b'%PDF-not-a-document','fake.pdf'),(active,'active.pdf'),(b'<html>attack</html>','fake.png'),(b'PK\x03\x04fake','fake.docx')]:
            response=self.call('patient-a','post','/upload/',data={'file':(io.BytesIO(raw),name)})
            self.assertEqual(response.status_code,400,(name,response.json))
        self.assertFalse(self.db.data.get('uploaded_files'))

    def test_file_responses_do_not_execute_content_or_follow_symlinks(self):
        from services.upload_clearance import checksum, POLICY
        raw = fixtures.pdf_bytes()
        path=Path(self.fixture.directory.name)/'synthetic.pdf';path.write_bytes(raw)
        self.db.collection('uploaded_files').document('synthetic.pdf').set({
            'patientId': 'record-a', 'scanState': 'clean', 'scanPolicy': POLICY, 'sourceSha256': checksum(raw),
            'scanner': {'engineVersion': 'synthetic', 'signatureUpdatedAt': '2026-01-01'},
        })
        result=self.call('doctor-a','get','/upload/synthetic.pdf')
        self.assertEqual(result.status_code,200);self.assertIn('attachment',result.headers['Content-Disposition']);self.assertIn('sandbox',result.headers['Content-Security-Policy']);result.close()
        for uid in ('doctor-a', 'secretary'):
            profile = self.db.data['users'][uid]
            original = profile.get('clinic')
            profile['clinic'] = 'Other Clinic'
            self.assertEqual(self.call(uid,'get','/upload/synthetic.pdf').status_code,403)
            if original is None:
                profile.pop('clinic')
            else:
                profile['clinic'] = original
        with patch.object(Path,'is_symlink',return_value=True):self.assertEqual(self.call('doctor-a','get','/upload/synthetic.pdf').status_code,404)

    def test_denial_logs_contain_metadata_not_tokens_or_submitted_content(self):
        with self.identity('admin',int(time.time())-400),self.assertLogs('security',level='WARNING') as logs:
            self.call('admin','post','/admin/users',json={'name':'private clinical marker','password':'credential marker'})
        output=' '.join(logs.output)
        self.assertIn('recent_sign_in_required',output);self.assertNotIn('private clinical',output);self.assertNotIn('credential marker',output)

class UploadAndAuditTests(unittest.TestCase):
    def test_production_rejects_unsigned_auth_emulator_and_non_origin_cors_configuration(self):
        import os
        from services.runtime import validate_production
        base={'APP_ENV':'production','ALLOWED_ORIGINS':'https://clinic.example.test','RATELIMIT_STORAGE_URI':'redis://private:6379','INTERNAL_AI_SECRET':'s'*32}
        for change in ({'FIREBASE_AUTH_EMULATOR_HOST':'127.0.0.1:19098'},{'ALLOWED_ORIGINS':'https://user:pass@clinic.example.test'},{'ALLOWED_ORIGINS':'https://clinic.example.test/path'},{'TENANCY_MODE':'multi-clinic'}):
            with patch.dict(os.environ,{**base,**change},clear=True),self.assertRaises(RuntimeError):validate_production()
    def archive(self,entries):
        output=io.BytesIO()
        with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED) as archive:
            for name,value in entries.items():archive.writestr(name,value)
        return output.getvalue()
    def test_docx_requires_a_real_container_and_rejects_macro_embedded_and_expansion_payloads(self):
        base={'[Content_Types].xml':'<Types/>','word/document.xml':'<document/>'}
        for dangerous in ({'word/vbaProject.bin':'macro'},{'word/embeddings/ole.bin':'embedded'},{'../escape':'path'},{'word/large.xml':'x'*2000000}):
            self.assertFalse(safe_document(self.archive({**base,**dangerous}),'docx'))
        self.assertFalse(safe_document(self.archive({'unrelated.txt':'not a document'}),'docx'))
        self.assertFalse(safe_document(b'legacy binary','doc'))
        self.assertTrue(safe_document(self.archive(base),'docx'))
        self.assertFalse(safe_document(self.archive({**base,'word/document.xml':'<!DOCTYPE x [<!ENTITY e SYSTEM "file:///private">]><document>&e;</document>'}),'docx'))
    def test_audit_transaction_refuses_overwrite_update_or_delete(self):
        tx=MagicMock();audit=AuditedTransaction(tx,MagicMock());ref=MagicMock(path='auditLogs/immutable')
        for action in (lambda:audit.set(ref,{}),lambda:audit.update(ref,{}),lambda:audit.delete(ref)):
            with self.assertRaises(ClinicalError):action()
        tx.set.assert_not_called();tx.delete.assert_not_called();tx.update.assert_not_called()
        audit.create(ref,{'action':'APPEND'});tx.create.assert_called_once()

"""Quarantine security boundaries with exact bytes and controlled scanner replies."""
import io
import unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from unittest.mock import patch
import test_phase1_access as fixtures
from services import upload_clearance as clearance
from services.clinical_contract import ClinicalError
from services.malware_scanner import ScanUnavailable

class UploadQuarantineTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.Phase1AccessTests();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.fixture.clearance_gate.stop();self.fixture.clearance_store.stop();self.fixture.inline_scan.stop()
        self.db=self.fixture.db;self.root=Path(self.fixture.directory.name)
        import fitz
        with fitz.open() as pdf:
            pdf.new_page().insert_text((30,30),'Harmless synthetic test document')
            self.raw=pdf.tobytes()
    def upload(self):
        result=self.fixture.call('patient-a','post','/upload/',data={'file':(io.BytesIO(self.raw),'patient-report.pdf')},content_type='multipart/form-data')
        self.assertEqual(result.status_code,202,result.json)
        return result.json['filename']
    def clean(self,path):
        return {'verdict':'clean','engine':'Synthetic scanner','engineVersion':'unit-v1','signatureVersion':'test','signatureUpdatedAt':datetime.now(timezone.utc)}
    def process(self,name,scanner=None):return clearance.process_one(self.db,name,self.root,scanner or self.clean)
    def test_received_bytes_are_private_and_cannot_download_or_link_before_scanning(self):
        name=self.upload();self.assertFalse((self.root/name).exists());self.assertEqual((self.root/'.quarantine'/name).read_bytes(),self.raw)
        self.assertEqual(self.fixture.call('patient-a','get','/upload/'+name).status_code,423)
        self.assertEqual(self.fixture.call('doctor-a','get','/upload/'+name).status_code,423)
        result=self.fixture.call('patient-a','post','/laboratory/submissions',json={'filename':name,'fileUrl':'/api/v1/upload/'+name,'documentCategory':'other'})
        self.assertEqual(result.status_code,423,result.json);self.assertFalse(self.db.data.get('laboratory'))
    def test_clean_exact_bytes_can_be_downloaded_and_submission_remains_idempotent(self):
        name=self.upload();self.assertEqual(self.process(name),'clean')
        response=self.fixture.call('patient-a','get','/upload/'+name);self.assertEqual(response.status_code,200);self.assertEqual(response.data,self.raw)
        command={'filename':name,'fileUrl':'/api/v1/upload/'+name,'documentCategory':'other'}
        first=self.fixture.call('patient-a','post','/laboratory/submissions',json=command)
        second=self.fixture.call('patient-a','post','/laboratory/submissions',json=command)
        self.assertEqual(first.status_code,201,first.json);self.assertEqual(first.json['lab']['id'],second.json['lab']['id'])
    def test_another_patient_cannot_read_status_bytes_or_queue_or_retry(self):
        name=self.upload()
        for tail in ('','/scan'):self.assertEqual(self.fixture.call('patient-b','get','/upload/'+name+tail).status_code,403)
        self.assertEqual(self.fixture.call('patient-b','post','/upload/'+name+'/scan',json={}).status_code,403)
        self.assertEqual(self.fixture.call('patient-b','get','/upload/security').json['data'],[])
    def test_outage_timeout_stale_or_ambiguous_reply_never_clear_a_file(self):
        for mode in ('outage','timeout','stale','ambiguous','publish-error'):
            with self.subTest(mode=mode):
                name=self.upload()
                def scanner(path):
                    if mode=='outage':raise ScanUnavailable('scanner-unavailable')
                    if mode=='timeout':raise TimeoutError()
                    row=self.clean(path)
                    if mode=='stale':row['signatureUpdatedAt']-=timedelta(days=3)
                    if mode=='ambiguous':row['verdict']='unknown'
                    if mode=='publish-error':(self.root/name).mkdir()
                    return row
                self.assertEqual(self.process(name,scanner),'scan-failed')
                self.assertEqual(self.fixture.call('patient-a','get','/upload/'+name).status_code,423)
    def test_infected_verdict_is_rejected_and_cannot_be_retried(self):
        name=self.upload()
        self.assertEqual(self.process(name,lambda p:{**self.clean(p),'verdict':'rejected'}),'rejected')
        self.assertEqual(self.fixture.call('patient-a','post','/upload/'+name+'/scan',json={}).status_code,409)
        self.assertTrue((self.root/'.quarantine'/name).is_file())
    def test_hash_changes_invalidate_download_and_cannot_launder_source_on_retry(self):
        name=self.upload();self.process(name);(self.root/name).write_bytes(self.raw+b'changed')
        self.assertEqual(self.fixture.call('patient-a','get','/upload/'+name).status_code,423)
        self.assertEqual(self.fixture.call('patient-a','post','/upload/'+name+'/scan',json={}).status_code,409)
    def test_hash_changes_during_scanning_and_expired_worker_do_not_publish_clearance(self):
        name=self.upload()
        def mutate(path):path.write_bytes(self.raw+b'changed');return self.clean(path)
        self.assertEqual(self.process(name,mutate),'scan-failed')
        second=self.upload()
        def reclaim(path):self.db.data['uploaded_files'][second]['scanLease']='new-worker';return self.clean(path)
        self.process(second,reclaim)
        self.assertEqual(self.db.data['uploaded_files'][second]['scanState'],'scanning')
        self.assertEqual(self.fixture.call('patient-a','get','/upload/'+second).status_code,423)
    def test_historical_source_is_unscanned_until_explicit_retry_and_retained(self):
        name='historical.pdf';(self.root/name).write_bytes(self.raw)
        self.db.data.setdefault('uploaded_files',{})[name]={'ownerId':'patient-a','state':'linked','resultId':'historical','patientId':'record-a'}
        self.assertEqual(self.fixture.call('patient-a','get','/upload/'+name).status_code,423)
        result=self.fixture.call('patient-a','post','/upload/'+name+'/scan',json={});self.assertEqual(result.status_code,202,result.json)
        self.process(name);self.assertEqual((self.root/name).read_bytes(),self.raw);self.assertEqual(self.db.data['uploaded_files'][name]['resultId'],'historical')
    def test_retry_does_not_steal_live_lease_or_duplicate_uploads(self):
        name=self.upload();row=self.db.data['uploaded_files'][name]
        row.update(scanState='scanning',scanLease='live',scanLeaseUntil=datetime.now(timezone.utc)+timedelta(minutes=1))
        self.assertIsNone(self.process(name));self.assertEqual(self.fixture.call('patient-a','post','/upload/'+name+'/scan',json={}).status_code,409)
        row.update(scanLeaseUntil=datetime.now(timezone.utc)-timedelta(seconds=1))
        self.assertEqual(self.process(name),'clean');self.assertEqual(len(self.db.data['uploaded_files']),1)
    def test_client_cannot_supply_trusted_generation_or_scan_clearance(self):
        name=self.upload()
        result=self.fixture.call('patient-a','post','/upload/'+name+'/scan',json={'scanState':'clean','scanPolicy':'trusted-generation-v1'})
        self.assertEqual(result.status_code,400);self.assertEqual(self.db.data['uploaded_files'][name]['scanState'],'quarantined')
    def test_delete_reclaims_quarantine_but_linked_documents_are_retained(self):
        name=self.upload();self.assertEqual(self.fixture.call('patient-a','delete','/upload/'+name).status_code,200)
        self.assertFalse((self.root/'.quarantine'/name).exists());self.assertNotIn(name,self.db.data['uploaded_files'])
    def test_trusted_generation_is_bound_to_server_provenance_and_exact_bytes(self):
        name='generated.pdf';(self.root/name).write_bytes(self.raw)
        self.db.data.setdefault('uploaded_files',{})[name]={'ownerId':'doctor-a','state':'linked',**clearance.trusted_generated(self.raw,'document_jobs/synthetic')}
        self.assertEqual(self.fixture.call('doctor-a','get','/upload/'+name).status_code,200)
        self.db.data['uploaded_files'][name].pop('generationProvenance')
        self.assertEqual(self.fixture.call('doctor-a','get','/upload/'+name).status_code,423)
    def test_ocr_direct_entry_and_clinical_document_review_require_clearance(self):
        name=self.upload()
        with patch('firebase_admin.firestore.client',return_value=self.db),patch.dict('os.environ',{'UPLOAD_FOLDER':str(self.root)}):
            from services.document_processing import read_saved_document
            with self.assertRaises(ClinicalError):read_saved_document(name)
        self.db.data['laboratory']={'report':{'filename':name,'fileUrl':'/api/v1/upload/'+name,'patientId':'record-a','revision':1,'state':'submitted'}}
        response=self.fixture.call('doctor-a','post','/laboratory/report/document-review',json={'action':'reviewed','expectedRevision':1})
        self.assertEqual(response.status_code,423,response.json)

    def test_backup_preserves_quarantine_without_granting_clearance(self):
        from services.recovery import create_bundle,verify_bundle
        name=self.upload();key=b'x'*32
        bundle=create_bundle({},self.root,'demo-security',key)
        manifest,files=verify_bundle(bundle,key)
        self.assertEqual(files['.quarantine/'+name],self.raw)
        self.assertNotIn(name,files)

    def test_a_changed_historical_original_is_not_overwritten_during_scan(self):
        name='history.pdf';(self.root/name).write_bytes(self.raw)
        clearance.store(self.db,self.root,name,self.raw,{'state':'linked','ownerId':'patient-a'})
        changed=self.raw+b'changed';(self.root/name).write_bytes(changed)
        self.assertEqual(self.process(name),'scan-failed');self.assertEqual((self.root/name).read_bytes(),changed)

if __name__=='__main__':unittest.main()

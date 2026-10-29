"""Patient record readers and recoverable originals; synthetic accounts/storage only."""
import copy, hashlib, io, json, unittest
from pathlib import Path
from unittest.mock import patch
import test_phase1_access as access


class AndroidPatientRecordsTests(unittest.TestCase):
    def setUp(self):
        access.Phase1AccessTests.setUp(self)
        transaction=patch('services.clinical_contract.atomic',side_effect=access.memory_atomic)
        transaction.start();self.addCleanup(transaction.stop)
    call = access.Phase1AccessTests.call

    def request_record(self):
        contract=json.loads((Path(__file__).resolve().parents[2]/'security-tests/fixtures/android-patient-records-contract.json').read_text())
        response=self.call('patient-a','post','/requests/',json=contract['request'])
        self.assertEqual(response.status_code,201,response.json)
        return response.json['request']['id']

    def test_request_detail_is_own_only_and_hides_unreleased_originals(self):
        key=self.request_record();row=self.db.data['requests'][key]
        row.update(draftFileUrl='/api/v1/upload/draft.pdf',finalFileUrl='/api/v1/upload/final.pdf',fileUrl='/api/v1/upload/final.pdf',finalDigest='private',submissionFingerprint='private')
        result=self.call('patient-a','get','/requests/'+key)
        self.assertEqual(result.status_code,200,result.json)
        for name in ('draftFileUrl','finalFileUrl','fileUrl','finalDigest','submissionFingerprint'):
            self.assertNotIn(name,result.json['request'])
        self.assertEqual(self.call('patient-b','get','/requests/'+key).status_code,403)
        self.assertEqual(self.call('doctor-a','get','/requests/'+key).status_code,403)
        self.assertEqual(self.call('patient-a','get','/requests/missing').status_code,404)

    def test_exact_released_copy_enforces_final_digest_and_owner(self):
        key=self.request_record();raw=b'%PDF-synthetic final';name='released.pdf'
        (Path(self.directory.name)/name).write_bytes(raw)
        row=self.db.data['requests'][key];url='/api/v1/upload/'+name
        row.update(status='Released',fileUrl=url,finalFileUrl=url,finalDigest=hashlib.sha256(raw).hexdigest())
        response=self.call('patient-a','get','/requests/'+key+'/released-document')
        try:self.assertEqual(response.status_code,200);self.assertEqual(response.data,raw);self.assertEqual(response.headers['Cache-Control'],'no-store')
        finally:response.close()
        self.assertEqual(self.call('patient-b','get','/requests/'+key+'/released-document').status_code,403)
        (Path(self.directory.name)/name).write_bytes(b'%PDF-changed')
        self.assertEqual(self.call('patient-a','get','/requests/'+key+'/released-document').status_code,409)

    def test_unreleased_unapproved_or_changed_document_never_downloads(self):
        key=self.request_record();row=self.db.data['requests'][key]
        path='/requests/'+key+'/released-document'
        self.assertEqual(self.call('patient-a','get',path).status_code,409)
        raw=b'%PDF-synthetic approval';(Path(self.directory.name)/'approved.pdf').write_bytes(raw)
        row.update(type='Medical Certificate',status='Released',fileUrl='/api/v1/upload/approved.pdf',finalFileUrl='/api/v1/upload/approved.pdf',finalDigest=hashlib.sha256(raw).hexdigest())
        self.assertEqual(self.call('patient-a','get',path).status_code,409)
        row['approval']={'fileDigest':row['finalDigest']}
        response=self.call('patient-a','get',path)
        try:self.assertEqual(response.status_code,200)
        finally:response.close()
        row['fileUrl']='/api/v1/upload/other.pdf'
        self.assertEqual(self.call('patient-a','get',path).status_code,409)

    def test_patient_signed_visit_returns_immutable_note_addenda_and_exact_orders(self):
        self.db.data.setdefault('consultations',{})['signed-native']={'patientId':'record-a','status':'Finalized','soap':{'subjective':'Signed original','plan':'Original plan'},'finalDiagnosis':'Clinician diagnosis','clinicalSnapshot':{'vitals':{'temperature':0}},'aiData':{'private':'excluded'},'completionFingerprint':'private'}
        self.db.data.setdefault('orders',{}).update({'same-visit':{'patientId':'record-a','consultationId':'signed-native','type':'Laboratory Request'},'draft-order':{'patientId':'record-a','consultationId':'signed-native','status':'unsigned'},'different-patient':{'patientId':'record-b','consultationId':'signed-native'},'different-visit':{'patientId':'record-a','consultationId':'another'}})
        before=copy.deepcopy(self.db.data['consultations']['signed-native'])
        response=self.call('patient-a','get','/consultations/patient-record/signed-native')
        self.assertEqual(response.status_code,200,response.json)
        row=response.json['consultation'];self.assertEqual(row['soap']['subjective'],'Signed original');self.assertEqual(row['clinicalSnapshot']['vitals']['temperature'],0)
        self.assertIn('addenda',row);self.assertNotIn('aiData',row);self.assertNotIn('completionFingerprint',row)
        self.assertEqual([r['id'] for r in response.json['orders']],['same-visit'])
        self.assertEqual(self.db.data['consultations']['signed-native'],before)
        self.assertEqual(self.call('patient-b','get','/consultations/patient-record/signed-native').status_code,403)
        self.assertEqual(self.call('secretary','get','/consultations/patient-record/signed-native').status_code,403)

    def test_unsigned_visit_and_missing_record_are_not_signed_history(self):
        self.db.data.setdefault('consultations',{})['draft-native']={'patientId':'record-a','status':'Draft','soap':{'subjective':'private draft'}}
        self.assertEqual(self.call('patient-a','get','/consultations/patient-record/draft-native').status_code,409)
        self.assertEqual(self.call('patient-a','get','/consultations/patient-record/missing').status_code,404)

    def pdf(self):
        import fitz
        doc=fitz.open();page=doc.new_page();page.insert_text((72,72),'Synthetic patient report')
        try:return doc.tobytes()
        finally:doc.close()

    def upload(self,key,raw,ext='pdf',actor='patient-a'):
        access.Phase1AccessTests.seed_session(self,actor)
        return self.client.post('/api/v1/upload/',data={'file':(io.BytesIO(raw),'original.'+ext)},content_type='multipart/form-data',headers={'Authorization':'Bearer '+actor,'X-Upload-Request-ID':key})

    def test_keyed_upload_replays_one_original_and_recovers_lost_response(self):
        raw=self.pdf();first=self.upload('native-original-one',raw)
        self.assertIn(first.status_code,(201,202),first.json)
        name=first.json['filename'];replay=self.upload('native-original-one',raw)
        self.assertEqual(replay.status_code,200,replay.json);self.assertEqual(replay.json['filename'],name)
        self.assertEqual(len(self.db.data['upload_request_commands']),1)
        status=self.call('patient-a','post','/upload/request-status',json={'requestId':'native-original-one','extension':'pdf','sha256':hashlib.sha256(raw).hexdigest()})
        self.assertEqual(status.json['state'],'confirmed');self.assertEqual(status.json['upload']['filename'],name)
        other=self.call('patient-b','post','/upload/request-status',json={'requestId':'native-original-one','extension':'pdf','sha256':hashlib.sha256(raw).hexdigest()})
        self.assertEqual(other.json['state'],'unconfirmed')
        changed=self.pdf()+b'\n% changed'
        self.assertEqual(self.upload('native-original-one',changed).status_code,409)

    def test_key_cannot_switch_original_extension_or_receipt_digest(self):
        raw=self.pdf();self.assertIn(self.upload('native-key-bound',raw).status_code,(201,202))
        import struct,zlib
        # A valid single pixel PNG; no scanner or provider network call.
        def chunk(kind,value):return struct.pack('>I',len(value))+kind+value+struct.pack('>I',zlib.crc32(kind+value)&0xffffffff)
        png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',1,1,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(b'\x00\xff\xff\xff'))+chunk(b'IEND',b'')
        self.assertEqual(self.upload('native-key-bound',png,'png').status_code,409)
        self.assertEqual(self.call('patient-a','post','/upload/request-status',json={'requestId':'native-key-bound','extension':'pdf','sha256':'0'*64}).status_code,409)
        self.assertEqual(self.upload('bad key',raw).status_code,400)

    def test_clearance_failure_blocks_native_release_even_with_approved_metadata(self):
        from services.clinical_contract import ClinicalError
        key=self.request_record();self.db.data['requests'][key].update(status='Released',fileUrl='/api/v1/upload/test.pdf',finalFileUrl='/api/v1/upload/test.pdf',finalDigest='x')
        with patch('services.upload_clearance.require_clean',side_effect=ClinicalError('Not clean',409)):
            self.assertEqual(self.call('patient-a','get','/requests/'+key+'/released-document').status_code,409)

    def test_receipt_absence_is_read_only_and_malformed_references_rejected(self):
        before=copy.deepcopy(self.db.data)
        result=self.call('patient-a','post','/upload/request-status',json={'requestId':'native-absent','extension':'pdf','sha256':'0'*64})
        self.assertEqual(result.json['state'],'unconfirmed')
        self.assertEqual(self.db.data.get('uploaded_files'),before.get('uploaded_files'))
        for body in ([],{'requestId':'../escape','extension':'pdf','sha256':'0'*64},{'requestId':'native-absent','extension':[], 'sha256':'0'*64}):
            self.assertEqual(self.call('patient-a','post','/upload/request-status',json=body).status_code,400)

    def test_lost_upload_acknowledgement_recovers_existing_file_without_new_key(self):
        from services import upload_clearance
        existing=upload_clearance.store
        def lost_ack(*args,**kwargs):
            existing(*args,**kwargs)
            raise RuntimeError('Synthetic response lost after commit')
        raw=self.pdf()
        with patch.object(upload_clearance,'store',side_effect=lost_ack):
            self.assertEqual(self.upload('native-lost-ack',raw).status_code,503)
        before=set(self.db.data['uploaded_files'])
        replay=self.upload('native-lost-ack',raw)
        self.assertEqual(replay.status_code,200,replay.json)
        self.assertEqual(set(self.db.data['uploaded_files']),before)
        self.assertEqual(len(self.db.data['upload_request_commands']),1)

    def test_metadata_failure_preserves_original_and_does_not_invent_receipt(self):
        from services import upload_clearance
        raw=self.pdf()
        with patch.object(upload_clearance,'atomic',side_effect=RuntimeError('Synthetic storage acknowledgement unavailable')):
            self.assertEqual(self.upload('native-no-metadata',raw).status_code,503)
        digest=hashlib.sha256(raw).hexdigest()
        result=self.call('patient-a','post','/upload/request-status',json={'requestId':'native-no-metadata','extension':'pdf','sha256':digest})
        self.assertEqual(result.json['state'],'unconfirmed')
        self.assertEqual(len(list((Path(self.directory.name)/'.quarantine').glob('native_*.pdf'))),1)
        self.assertEqual(self.upload('native-no-metadata',raw).status_code,503)
        self.assertEqual(len(list((Path(self.directory.name)/'.quarantine').glob('native_*.pdf'))),1)

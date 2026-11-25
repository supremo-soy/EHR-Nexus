import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
import test_phase1_access as fixtures
from services.document_processing import read_saved_document, positioned_rows
from services.task_queue import DurableTaskQueue


class DocumentProcessingTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Phase1AccessTests(); self.fixture.setUp(); self.addCleanup(self.fixture.doCleanups)
        self.db = self.fixture.db
        self.db.data['uploaded_files'] = {'sample.pdf':{'ownerId':'patient-a','state':'unattached','originalFilename':'sample.pdf'}}
        self.db.data['orders'] = {'own':{'patientId':'record-a','type':'Laboratory Request','status':'pending'}}
        self.patch = patch('services.document_processing.atomic', side_effect=fixtures.memory_atomic)
        self.patch.start(); self.addCleanup(self.patch.stop)
        self.now = datetime.now(timezone.utc)+timedelta(seconds=1)
        self.queue = DurableTaskQueue(self.db)

    def call(self, actor, path, body):
        return self.fixture.call(actor,'post',path,json=body)

    def submit(self, category='laboratory', **extra):
        response=self.call('patient-a','/laboratory/submissions',{'filename':'sample.pdf','fileUrl':'/api/v1/upload/sample.pdf','documentCategory':category,**extra})
        self.assertEqual(response.status_code,201,response.json)
        key=response.json['lab']['id']
        return key, self.db.data['laboratory'][key]

    def output(self):
        return {'biomarkers':[{'name':'Synthetic WBC','value':8.2,'unit':'10^9/L','referenceRange':'4-11','status':'uninterpreted','sourceText':'Synthetic WBC 8.2'}],
                'processingState':'extracted','ocrProvenance':{'engine':'synthetic-local','parserVersion':'2.2.0','verification':'pending-clinical-verification'}}

    def test_submission_and_read_job_are_atomic_and_idempotent(self):
        key,row=self.submit()
        task=row['processingTaskId'];self.assertEqual(self.db.data['tasks'][task]['kind'],'lab-read')
        self.assertNotIn('processingTaskId',self.fixture.call('patient-a','get',f'/laboratory/{key}').json['lab'])
        self.assertEqual(self.submit()[0],key)
        self.assertEqual(len([r for r in self.db.data['tasks'].values() if r.get('kind')=='lab-read']),1)

    def test_non_laboratory_documents_do_not_run_biomarker_parser(self):
        _,row=self.submit(category='imaging')
        self.assertEqual(row['processingState'],'not-applicable')
        self.assertNotIn('processingTaskId',row)

    def test_existing_order_upload_entry_point_also_queues_reading(self):
        response=self.call('patient-a','/orders/own/results',{'fileUrl':'/api/v1/upload/sample.pdf'})
        self.assertEqual(response.status_code,201,response.json)
        self.assertEqual(response.json['lab']['processingState'],'queued')
        self.assertNotIn('processingTaskId',response.json['lab'])

    def test_processing_does_not_complete_order_or_verify_results(self):
        key,row=self.submit(orderId='own');job=self.queue.claim(row['processingTaskId'],self.now)
        self.assertEqual(self.db.data['laboratory'][key]['processingState'],'reading')
        self.assertTrue(self.queue.finish(job,self.output(),now=self.now+timedelta(seconds=1)))
        row=self.db.data['laboratory'][key]
        self.assertEqual(row['processingState'],'extracted');self.assertEqual(row['state'],'extracted')
        self.assertEqual(row['observationVerificationState'],'unverified')
        self.assertEqual(row['documentReviewState'],'awaiting-review')
        self.assertEqual(self.db.data['orders']['own']['status'],'submitted')
        self.assertIsNone(self.db.data['tasks'][job['id']]['result'])
        self.assertEqual(self.fixture.call('patient-a','get',f'/laboratory/{key}').json['lab']['biomarkers'],[])
        self.assertEqual(self.fixture.call('secretary','get',f'/laboratory/{key}').json['lab']['biomarkers'],[])
        self.assertEqual(len(self.fixture.call('doctor-a','get',f'/laboratory/{key}').json['lab']['biomarkers']),1)

    def test_intake_check_during_reading_preserves_job_and_clinical_states(self):
        key,row=self.submit();job=self.queue.claim(row['processingTaskId'],self.now)
        response=self.call('secretary',f'/laboratory/{key}/intake',{'expectedRevision':1,'confirmedPatient':True,'confirmedReadable':True})
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(response.json['lab']['documentReviewState'],'awaiting-review')
        self.assertTrue(self.queue.finish(job,self.output(),now=self.now+timedelta(seconds=1)))
        row=self.db.data['laboratory'][key];self.assertEqual(row['intakeState'],'checked');self.assertEqual(row['revision'],3)

    def test_worker_restart_fences_late_result(self):
        key,row=self.submit();first=self.queue.claim(row['processingTaskId'],self.now)
        second=self.queue.claim(row['processingTaskId'],self.now+timedelta(seconds=661))
        self.assertNotEqual(first['leaseId'],second['leaseId'])
        self.assertFalse(self.queue.finish(first,self.output(),now=self.now+timedelta(seconds=662)))
        self.assertTrue(self.queue.finish(second,self.output(),now=self.now+timedelta(seconds=662)))
        self.assertEqual(self.db.data['laboratory'][key]['revision'],2)

    def test_manual_corrections_are_not_overwritten_by_pending_read(self):
        key,row=self.submit();job=self.queue.claim(row['processingTaskId'],self.now)
        result=self.call('doctor-a',f'/laboratory/{key}/review',{'expectedRevision':1,'state':'extracted','biomarkers':[{'name':'Manual result','value':9}], 'ocrProvenance':{'engine':'manual'}})
        self.assertEqual(result.status_code,200,result.json)
        self.queue.finish(job,self.output(),now=self.now+timedelta(seconds=1))
        self.assertEqual(self.db.data['laboratory'][key]['biomarkers'][0]['name'],'Manual result')

    def test_replacement_request_stops_original_job(self):
        key,row=self.submit();job=self.queue.claim(row['processingTaskId'],self.now)
        response=self.call('secretary',f'/laboratory/{key}/document-review',{'expectedRevision':1,'action':'replacement-requested','reason':'Incomplete photo'})
        self.assertEqual(response.status_code,200,response.json)
        self.queue.finish(job,self.output(),now=self.now+timedelta(seconds=1))
        self.assertEqual(self.db.data['laboratory'][key]['processingState'],'skipped')
        self.assertEqual(self.db.data['laboratory'][key]['biomarkers'],[])

    def test_bounded_failures_keep_original_and_allow_retry(self):
        key,row=self.submit();task=row['processingTaskId'];now=self.now
        for attempt in range(3):
            job=self.queue.claim(task,now);self.assertIsNotNone(job)
            self.queue.finish(job,failed=True,now=now+timedelta(seconds=1));now+=timedelta(seconds=20)
        self.assertEqual(self.db.data['laboratory'][key]['processingState'],'failed')
        self.assertEqual(self.db.data['laboratory'][key]['fileUrl'],'/api/v1/upload/sample.pdf')
        response=self.call('secretary',f'/laboratory/{key}/retry-reading',{'expectedRevision':1})
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(self.db.data['laboratory'][key]['processingGeneration'],2)
        self.assertEqual(response.json['lab']['processingState'],'queued')
        self.assertNotEqual(self.db.data['laboratory'][key]['processingTaskId'],task)

    def test_intake_permissions_confirmations_and_conflicts(self):
        key,_=self.submit();body={'expectedRevision':1,'confirmedPatient':True,'confirmedReadable':True}
        self.assertEqual(self.call('patient-a',f'/laboratory/{key}/intake',body).status_code,403)
        self.assertEqual(self.call('secretary',f'/laboratory/{key}/intake',{**body,'biomarkers':[]}).status_code,400)
        self.assertEqual(self.call('secretary',f'/laboratory/{key}/intake',{**body,'confirmedReadable':False}).status_code,400)
        self.assertEqual(self.call('secretary',f'/laboratory/{key}/intake',{**body,'expectedRevision':0}).status_code,409)
        self.assertEqual(self.call('patient-a',f'/laboratory/{key}/retry-reading',{'expectedRevision':1}).status_code,403)

    def test_malformed_worker_output_retries_without_publishing(self):
        key,row=self.submit();job=self.queue.claim(row['processingTaskId'],self.now)
        self.queue.finish(job,{'biomarkers':[{'name':'Invalid','value':float('inf')}],'processingState':'verified'},now=self.now+timedelta(seconds=1))
        self.assertEqual(self.db.data['laboratory'][key]['biomarkers'],[])
        self.assertEqual(self.db.data['laboratory'][key]['processingState'],'queued')

    def test_source_file_mismatch_and_expired_claim_do_not_run(self):
        key,row=self.submit();task=row['processingTaskId']
        self.db.data['task_payloads'][task]['args']={'0':'other-patient.pdf'}
        self.assertIsNone(self.queue.claim(task,self.now))
        self.assertEqual(self.db.data['laboratory'][key]['processingState'],'failed')


class LocalDocumentReaderTests(unittest.TestCase):
    def setUp(self):
        # Decoder tests use synthetic already-cleared bytes; scanner boundaries
        # are exercised separately in test_security_hardening_phase4.
        def source(db,name,*a,**kw):
            path=Path(os.environ['UPLOAD_FOLDER'])/name
            if not path.is_file():raise ValueError('Synthetic source unavailable')
            return path.read_bytes()
        for dependency in (patch('firebase_admin.firestore.client',return_value=None),
            patch('services.upload_clearance.require_clean',side_effect=source)):
            dependency.start();self.addCleanup(dependency.stop)
    def test_worker_child_reads_pdf_independently_of_the_api(self):
        import fitz
        from worker import execute
        with tempfile.TemporaryDirectory() as folder:
            with fitz.open() as document:
                page=document.new_page();page.insert_text((30,50),'Synthetic laboratory report: WBC 8.2 K/uL ref 4-11')
                document.save(Path(folder)/'synthetic.pdf')
            with patch.dict(os.environ,{'UPLOAD_FOLDER':folder}):
                success,result=execute({'kind':'lab-read','args':['synthetic.pdf']},timeout=30)
            self.assertTrue(success)
            self.assertEqual(result['biomarkers'][0]['value'],8.2)
            self.assertEqual(result['ocrProvenance']['verification'],'pending-clinical-verification')
    def test_real_pdf_text_columns_extract_without_ocr(self):
        import fitz
        with tempfile.TemporaryDirectory() as folder:
            file=Path(folder)/'synthetic.pdf'
            with fitz.open() as pdf:
                page=pdf.new_page()
                for y,cells in [(50,['TEST NAME','UNIT','REFERENCE RANGE','RESULT']),
                                (80,['Hemoglobin','g/L','140-165','150']),
                                (110,['MCV','fL','80-96','88'])]:
                    for x,cell in zip([30,180,280,440],cells):page.insert_text((x,y),cell)
                pdf.save(file)
            with patch.dict(os.environ,{'UPLOAD_FOLDER':folder}),patch('services.document_processing.ocr_image',side_effect=AssertionError('Text PDF should not require OCR')):
                result=read_saved_document('synthetic.pdf')
            self.assertEqual([row['value'] for row in result['biomarkers']],[150,88])
            self.assertEqual(result['ocrProvenance']['pages'][0]['method'],'pdf-text')
            self.assertEqual(result['processingState'],'extracted')

    def test_scanned_pdf_and_image_use_ocr_with_source_pages(self):
        import fitz
        from PIL import Image
        with tempfile.TemporaryDirectory() as folder:
            image=Path(folder)/'synthetic.png';Image.new('RGB',(100,100),'white').save(image)
            pdf=Path(folder)/'scanned.pdf'
            with fitz.open() as document:
                page=document.new_page();page.insert_image(page.rect,filename=str(image));document.save(pdf)
            with patch.dict(os.environ,{'UPLOAD_FOLDER':folder}),patch('services.document_processing.ocr_image',return_value=('WBC 8.2 K/uL ref 4-11',{'confidence':60,'quality':'unclear'})) as ocr:
                result=read_saved_document('scanned.pdf');self.assertEqual(result['processingState'],'partially-extracted')
                self.assertEqual(result['ocrProvenance']['pages'][0]['method'],'scanned-pdf-ocr')
                self.assertIn('Page 1',result['biomarkers'][0]['source']);self.assertEqual(ocr.call_count,1)
                result=read_saved_document('synthetic.png');self.assertEqual(result['processingState'],'partially-extracted')

    def test_missing_source_path_and_page_limits_are_bounded(self):
        import fitz
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,{'UPLOAD_FOLDER':folder}):
            with self.assertRaises(ValueError):read_saved_document('../outside.pdf')
            with self.assertRaises(ValueError):read_saved_document('missing.pdf')
            with fitz.open() as document:
                for _ in range(21):document.new_page()
                document.save(Path(folder)/'large.pdf')
            with self.assertRaises(ValueError):read_saved_document('large.pdf')

    def test_layout_keeps_multiword_labels_and_column_gaps(self):
        words=[{'text':'Red','x':0,'y':20,'w':15,'h':10},{'text':'Blood','x':20,'y':20,'w':25,'h':10},
               {'text':'Cell','x':50,'y':20,'w':15,'h':10},{'text':'3.06','x':200,'y':21,'w':25,'h':10}]
        self.assertEqual(positioned_rows(words),'Red Blood Cell\t3.06')

    def test_rotation_retry_recovers_only_an_unambiguous_reading(self):
        from PIL import Image
        from services.document_processing import read_image_page

        engine = {'engineIdentity': {'implementation': 'native-tesseract'}, 'quality': 'review-required'}
        unreadable = ('Unreadable scan', {**engine, 'quality': 'unclear'})
        wbc = ('WBC 8.2 K/uL ref 4-11', engine)
        conflicting = ('WBC 82 K/uL ref 4-11', engine)
        with Image.new('RGB', (200, 100), 'white') as image:
            with patch('services.document_processing.ocr_image', side_effect=[unreadable, unreadable, unreadable, wbc]) as ocr:
                text, metadata, retries = read_image_page(image, 6)
                self.assertEqual(text, wbc[0])
                self.assertEqual(metadata['rotationDegrees'], 270)
                self.assertEqual(retries, 3)
                self.assertEqual(ocr.call_count, 4)
            with patch('services.document_processing.ocr_image', side_effect=[unreadable, conflicting, unreadable, wbc]):
                text, metadata, _ = read_image_page(image, 6)
                self.assertEqual(text, unreadable[0])
                self.assertTrue(metadata['orientationAmbiguous'])
                self.assertEqual(metadata['quality'], 'needs-review')
            with patch('services.document_processing.ocr_image', return_value=unreadable) as ocr:
                self.assertEqual(read_image_page(image, 0)[0], unreadable[0])
                ocr.assert_called_once()

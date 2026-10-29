import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import test_phase1_access as fixture
from services.task_queue import DurableTaskQueue


class DocumentNotificationTests(unittest.TestCase):
    setUp = fixture.Phase1AccessTests.setUp
    call = fixture.Phase1AccessTests.call

    def upload(self, name='sample.pdf', actor='patient-a', **extra):
        self.db.data.setdefault('uploaded_files', {})[name] = {'ownerId':actor, 'state':'unattached'}
        body={'filename':name,'fileUrl':'/api/v1/upload/'+name,'documentCategory':'laboratory',**extra}
        if actor != 'patient-a': body['patientId']='record-a'
        response=self.call(actor,'post','/laboratory/submissions',json=body)
        self.assertEqual(response.status_code,201,response.json)
        return response.json['lab']['id'],body

    def updates(self,event=None):
        from workflow_notice_support import drain
        drain(self.db)
        return [row for row in self.db.data.get('notifications',{}).values()
                if row.get('kind')=='uploaded-document' and (not event or row['event']==event)]

    def review(self,key,action,revision=1,actor='doctor-a',reason=''):
        return self.call(actor,'post',f'/laboratory/{key}/document-review',
                         json={'expectedRevision':revision,'action':action,'reason':reason})

    def test_upload_is_private_scoped_and_idempotent(self):
        self.db.data['patients']['record-a']['assignedDoctorId']='doctor-a'
        self.db.data['users']['inactive-secretary']={'role':'Secretary','isActive':False}
        key,body=self.upload(notes='PRIVATE source note and result 123')
        first=len(self.updates())
        self.assertEqual({row['recipientId'] for row in self.updates()},{'patient-a','secretary','admin','doctor-a'})
        self.assertNotIn('PRIVATE',str(self.updates()));self.assertNotIn('Synthetic A',str(self.updates()))
        self.assertTrue(all('biomarkers' not in row and 'fileUrl' not in row and 'notes' not in row for row in self.updates()))
        self.assertEqual(self.call('patient-a','post','/laboratory/submissions',json=body).json['lab']['id'],key)
        self.assertEqual(len(self.updates()),first)
        self.assertEqual(self.call('patient-b','get','/notifications').json,[])
        patient_updates=self.call('patient-a','get','/notifications').json
        self.assertEqual(len(patient_updates),1)
        self.assertEqual(patient_updates[0]['documentId'],key)
        self.assertEqual(patient_updates[0]['href'],'/patient/records')
        self.assertEqual(self.call('doctor-b','get','/notifications').json,[])

    def test_staff_upload_notifies_linked_patient_and_responsible_order_doctor(self):
        self.db.data['orders']={'sample-order':{'patientId':'record-a','type':'Laboratory Request','status':'pending','doctorId':'doctor-a'}}
        self.upload(actor='secretary',orderId='sample-order')
        self.assertEqual({row['recipientId'] for row in self.updates()},{'patient-a','admin','doctor-a'})
        self.assertNotIn('doctor-b',{row['recipientId'] for row in self.updates()})

    def test_review_and_replacement_notify_only_the_patient_without_clinical_content(self):
        key,_=self.upload()
        self.assertEqual(self.review(key,'reviewed').status_code,200)
        self.assertEqual({row['recipientId'] for row in self.updates('reviewed')},{'patient-a'})
        self.assertEqual(self.db.data['laboratory'][key]['observationVerificationState'],'unverified')
        self.assertEqual(self.review(key,'reviewed',revision=2).status_code,200)
        self.assertEqual(len(self.updates('reviewed')),1)
        self.assertEqual(self.review(key,'replacement-requested',revision=3,actor='secretary',reason='PRIVATE reason').status_code,200)
        self.assertEqual(len(self.updates('replacement-requested')),1)
        self.assertNotIn('PRIVATE',str(self.updates('replacement-requested')))
        before=len(self.updates())
        self.assertEqual(self.review(key,'reviewed',revision=1).status_code,409)
        self.assertEqual(self.review(key,'reviewed',revision=4,actor='patient-a').status_code,403)
        self.assertEqual(len(self.updates()),before)

    def test_notification_failure_rolls_back_submission_and_queue(self):
        self.db.data['uploaded_files']={'sample.pdf':{'ownerId':'patient-a','state':'unattached'}}
        with patch('services.document_notifications.write_notifications',side_effect=RuntimeError('Synthetic transaction failure')):
            response=self.call('patient-a','post','/laboratory/submissions',json={'filename':'sample.pdf','fileUrl':'/api/v1/upload/sample.pdf'})
        self.assertEqual(response.status_code,500)
        self.assertFalse(self.db.data.get('laboratory'))
        self.assertFalse(self.updates())
        self.assertEqual(self.db.data['uploaded_files']['sample.pdf']['state'],'unattached')
        self.assertFalse([row for row in self.db.data['tasks'].values() if row.get('kind')=='lab-read'])

    def test_terminal_read_failure_notifies_intake_once_and_never_announces_a_result(self):
        key,_=self.upload();row=self.db.data['laboratory'][key]
        queue=DurableTaskQueue(self.db);now=datetime.now(timezone.utc)+timedelta(seconds=1)
        for attempt in range(3):
            job=queue.claim(row['processingTaskId'],now+timedelta(seconds=attempt*30))
            queue.finish(job,failed=True,now=now+timedelta(seconds=attempt*30+1))
            self.assertEqual(len(self.updates('reading-failed')),0 if attempt<2 else 2)
        self.assertFalse(queue.finish(job,failed=True,now=now+timedelta(seconds=65)))
        self.assertEqual({row['recipientId'] for row in self.updates('reading-failed')},{'secretary','admin'})
        self.assertEqual(len(self.updates('reading-failed')),2)
        self.assertEqual(self.db.data['laboratory'][key]['observationVerificationState'],'unverified')

    def test_all_recipient_reads_happen_before_transaction_writes(self):
        original_get=fixture.Document.get;original_stream=fixture.Query.stream
        def checked_get(ref,transaction=None):
            self.assertFalse(getattr(transaction,'writes',[]),'Read after transaction writes')
            return original_get(ref,transaction)
        def checked_stream(query,transaction=None):
            self.assertFalse(getattr(transaction,'writes',[]),'Query after transaction writes')
            return original_stream(query,transaction)
        with patch.object(fixture.Document,'get',checked_get),patch.object(fixture.Query,'stream',checked_stream):
            key,_=self.upload()
            self.assertEqual(self.review(key,'reviewed').status_code,200)
            self.assertEqual(self.review(key,'replacement-requested',revision=2,reason='Synthetic request').status_code,200)

    def test_full_upload_intake_read_review_and_verification_workflow(self):
        key,_=self.upload();row=self.db.data['laboratory'][key]
        response=self.call('secretary','post',f'/laboratory/{key}/intake',json={'expectedRevision':1,'confirmedPatient':True,'confirmedReadable':True})
        self.assertEqual(response.status_code,200,response.json)
        queue=DurableTaskQueue(self.db);now=datetime.now(timezone.utc)+timedelta(seconds=1)
        job=queue.claim(row['processingTaskId'],now)
        output={'processingState':'extracted','biomarkers':[{'name':'Synthetic result','value':8,'unit':'mg/L','sourceText':'Synthetic source result 8 mg/L'}],
                'ocrProvenance':{'engine':'synthetic','verification':'pending-clinical-verification'}}
        self.assertTrue(queue.finish(job,output,now=now+timedelta(seconds=1)))
        self.assertEqual(self.call('patient-a','get',f'/laboratory/{key}').json['lab']['biomarkers'],[])
        self.assertEqual(self.call('secretary','get',f'/laboratory/{key}').json['lab']['biomarkers'],[])
        self.assertFalse(self.updates('verified'))
        self.assertEqual(self.review(key,'reviewed',revision=3).status_code,200)
        self.assertEqual(self.call('patient-a','get',f'/laboratory/{key}').json['lab']['biomarkers'],[])
        response=self.call('doctor-a','post',f'/laboratory/{key}/review',json={'expectedRevision':4,'state':'verified','sourceCompared':True})
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(len(self.updates('reviewed')),1);self.assertEqual(len(self.updates('verified')),1)
        self.assertEqual(self.call('patient-a','get',f'/laboratory/{key}').json['lab']['biomarkers'][0]['value'],8)
        self.assertEqual(self.call('secretary','get',f'/laboratory/{key}').json['lab']['biomarkers'],[])
        self.assertFalse(queue.finish(job,output,now=now+timedelta(seconds=2)))
        self.assertEqual(len(self.updates('verified')),1)

    def test_replacement_receipt_links_the_new_document_and_notification_access_is_owned(self):
        key,_=self.upload()
        self.assertEqual(self.review(key,'replacement-requested',actor='secretary',reason='Synthetic clearer copy request').status_code,200)
        new_key,body=self.upload('replacement.pdf',replacesId=key,expectedReplacementRevision=2)
        self.assertEqual(self.db.data['laboratory'][key]['replacedBy'],new_key)
        self.assertEqual(self.db.data['laboratory'][key]['filename'],'sample.pdf')
        self.assertEqual(self.db.data['laboratory'][new_key]['replacesId'],key)
        self.assertTrue(any(row['documentId']==new_key for row in self.updates('submitted')))
        count=len(self.updates())
        self.assertEqual(self.call('patient-a','post','/laboratory/submissions',json=body).status_code,201)
        self.assertEqual(len(self.updates()),count)
        notice_id=next(k for k,row in self.db.data['notifications'].items() if row['recipientId']=='patient-a' and row['event']=='replacement-requested')
        self.assertEqual(self.call('patient-b','put',f'/notifications/{notice_id}/read').status_code,403)
        self.assertEqual(self.call('patient-a','put',f'/notifications/{notice_id}/read').status_code,200)

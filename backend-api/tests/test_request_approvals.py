import unittest
from pathlib import Path
import test_phase1_access as fixture

class RequestApprovalTests(unittest.TestCase):
    setUp = fixture.Phase1AccessTests.setUp
    call = fixture.Phase1AccessTests.call
    def document(self, name, owner='secretary'):
        (Path(self.directory.name) / name).write_bytes(b'%PDF-synthetic signed content')
        self.db.data.setdefault('uploaded_files', {})[name] = {'state': 'unattached', 'ownerId': owner, 'originalFilename': name}
        return '/api/v1/upload/' + name
    def create(self):
        response = self.call('patient-a', 'post', '/requests/', json={'type': 'Medical Certificate', 'reason': 'Synthetic', 'idempotencyKey': 'clinical'})
        self.key = response.json['request']['id']
        self.path = '/requests/' + self.key + '/actions'
        self.db.data['users']['doctor-a'].update(name='Synthetic Doctor', prcNumber='TEST-LICENSE', signatureUrl='data:image/png;base64,c3ludGhldGlj')
    def action(self, action, actor='secretary', **fields):
        revision = self.db.data['requests'][self.key].get('revision', 0)
        return self.call(actor, 'post', self.path, json={'action': action, 'expectedRevision': revision, **fields})
    def awaiting(self):
        self.create(); self.action('start')
        response = self.action('prepare', fileUrl=self.document('draft.pdf'), doctorId='doctor-a')
        self.assertEqual(response.status_code, 200, response.json)
    def test_clinical_flow_approval_bound_to_signed_document_and_patient_privacy(self):
        self.awaiting()
        self.assertEqual(self.action('release').status_code, 409)
        self.assertEqual(self.call('patient-a', 'get', '/upload/draft.pdf').status_code, 403)
        patient_row = self.call('patient-a', 'get', '/requests/').json[0]
        self.assertNotIn('draftFileUrl', patient_row)
        self.assertEqual(len(self.call('doctor-a', 'get', '/requests/').json), 1)
        self.assertEqual(self.call('doctor-b', 'get', '/requests/').json, [])
        signed = self.document('signed.pdf', 'doctor-a')
        self.assertEqual(self.action('approve', 'doctor-b', fileUrl=signed, signedAcknowledged=True).status_code, 403)
        approved = self.action('approve', 'doctor-a', fileUrl=signed, signedAcknowledged=True)
        self.assertEqual(approved.status_code, 200, approved.json)
        self.assertEqual(self.action('release', 'doctor-a').status_code, 403)
        self.assertEqual(self.action('release').status_code, 200)
        row = self.call('patient-a', 'get', '/requests/').json[0]
        self.assertEqual(row['fileUrl'], signed)
        self.assertNotIn('signatureSnapshot', row['approval'])
        self.assertEqual([event['status'] for event in row['history']], ['Pending Review', 'Processing', 'Awaiting Doctor Approval', 'Approved', 'Released'])
    def test_secretary_and_legacy_status_put_cannot_bypass_doctor_approval(self):
        self.awaiting()
        self.assertEqual(self.action('approve').status_code, 403)
        response = self.call('secretary', 'put', '/requests/' + self.key, json={'status': 'Released', 'fileUrl': self.document('replacement.pdf')})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.db.data['uploaded_files']['replacement.pdf']['state'], 'unattached')
    def test_decline_requires_reason_and_terminal_state_cannot_be_reopened(self):
        self.create()
        self.assertEqual(self.action('decline').status_code, 400)
        self.assertEqual(self.action('decline', reason='Synthetic request not supported').status_code, 200)
        self.assertEqual(self.action('start').status_code, 409)
        self.assertEqual(self.db.data['requests'][self.key]['declineReason'], 'Synthetic request not supported')
    def test_stale_revision_and_doctor_return_do_not_destroy_history(self):
        self.awaiting()
        self.assertEqual(self.action('return', 'doctor-a', reason='Correct the document').status_code, 200)
        self.assertEqual(self.db.data['requests'][self.key]['status'], 'Processing')
        self.assertEqual(self.action('decline', reason='stale', expectedRevision=0).status_code, 409)
        self.assertEqual(len(self.db.data['requests'][self.key]['history']), 4)
    def test_missing_signature_and_modified_document_block_approval_or_release(self):
        self.awaiting()
        signed = self.document('signed.pdf', 'doctor-a')
        self.db.data['users']['doctor-a']['signatureUrl'] = None
        self.assertEqual(self.action('approve', 'doctor-a', fileUrl=signed, signedAcknowledged=True).status_code, 409)
        self.db.data['users']['doctor-a']['signatureUrl'] = 'saved-signature'
        self.assertEqual(self.action('approve', 'doctor-a', fileUrl=signed, signedAcknowledged=True).status_code, 200)
        (Path(self.directory.name) / 'signed.pdf').write_bytes(b'%PDF-tampered')
        self.assertEqual(self.action('release').status_code, 409)
        self.assertEqual(self.db.data['requests'][self.key]['status'], 'Approved')

    def test_legacy_ready_copy_can_be_reopened_without_fabricating_approval(self):
        self.create()
        self.db.data['requests'][self.key].update(type='Medical Records', status='Approved', workflowVersion=1)
        self.assertEqual(self.action('release').status_code, 409)
        self.assertEqual(self.action('start').status_code, 200)
        self.assertEqual(self.db.data['requests'][self.key]['status'], 'Processing')

    def test_permission_change_after_authentication_is_rechecked_in_transaction(self):
        from unittest.mock import patch
        from services.record_request_workflow import read as original_read
        self.awaiting()
        signed = self.document('signed.pdf', 'doctor-a')
        def changed(ref, tx=None):
            if ref.path == 'users/doctor-a': return fixture.Snapshot('doctor-a', {'role': 'Patient'})
            return original_read(ref, tx)
        with patch('services.record_request_workflow.read', side_effect=changed):
            self.assertEqual(self.action('approve', 'doctor-a', fileUrl=signed, signedAcknowledged=True).status_code, 403)
        self.assertEqual(self.db.data['requests'][self.key]['status'], 'Awaiting Doctor Approval')

    def test_unavailable_reviewer_reopens_preparation_and_requires_fresh_approval(self):
        self.awaiting()
        self.db.data['users']['doctor-a']['isActive']=False
        self.assertEqual(self.action('reopen').status_code,400)
        self.assertEqual(self.action('reopen','patient-a',reason='Unavailable').status_code,403)
        old_revision=self.db.data['requests'][self.key]['revision']
        response=self.action('reopen',reason='Reviewer account deactivated')
        self.assertEqual(response.status_code,200,response.json)
        row=self.db.data['requests'][self.key]
        self.assertEqual(row['status'],'Processing')
        self.assertIsNone(row['assignedDoctorId'])
        self.assertIsNone(row['approval'])
        self.assertEqual(row['history'][-1]['previousDoctorId'],'doctor-a')
        self.assertEqual(self.action('release').status_code,409)
        self.assertEqual(self.action('prepare',expectedRevision=old_revision,fileUrl=self.document('new.pdf'),doctorId='doctor-b').status_code,409)
        self.db.data['users']['doctor-b'].update(name='Replacement Doctor',prcNumber='TEST-NEW',signatureUrl='saved-signature')
        self.assertEqual(self.action('prepare',fileUrl='/api/v1/upload/new.pdf',doctorId='doctor-b').status_code,200)
        signed=self.document('new-signed.pdf','doctor-b')
        response=self.action('approve','doctor-b',fileUrl=signed,signedAcknowledged=True)
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(self.action('reopen',reason='Cannot replace approved signature').status_code,409)
        self.assertEqual(self.action('release').status_code,200)
        self.assertEqual(self.db.data['requests'][self.key]['approval']['doctorId'],'doctor-b')

    def test_active_reviewer_cannot_be_bypassed_with_reopen(self):
        self.awaiting()
        self.assertEqual(self.action('reopen',reason='Use a different signer').status_code,409)
        self.assertEqual(self.action('reopen','doctor-a',reason='Use another signer').status_code,403)
        self.assertEqual(self.db.data['requests'][self.key]['status'],'Awaiting Doctor Approval')

    def test_missing_draft_can_be_returned_and_reprepared(self):
        self.awaiting()
        (Path(self.directory.name)/'draft.pdf').unlink()
        response=self.action('return','doctor-a',reason='Draft is unavailable; prepare a replacement')
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(self.action('prepare',fileUrl=self.document('replacement.pdf'),doctorId='doctor-a').status_code,200)

    def test_missing_approved_document_recovery_retains_audit_and_requires_new_signature(self):
        self.awaiting()
        signed=self.document('signed.pdf','doctor-a')
        self.assertEqual(self.action('approve','doctor-a',fileUrl=signed,signedAcknowledged=True).status_code,200)
        self.assertEqual(self.action('recover',reason='Healthy file cannot be replaced').status_code,409)
        (Path(self.directory.name)/'signed.pdf').unlink()
        self.assertEqual(self.action('release').status_code,409)
        self.assertEqual(self.action('recover','doctor-a',reason='Staff only').status_code,403)
        self.assertEqual(self.action('recover').status_code,400)
        previous_revision=self.db.data['requests'][self.key]['revision']
        response=self.action('recover',reason='Final signed file is missing')
        self.assertEqual(response.status_code,200,response.json)
        row=self.db.data['requests'][self.key]
        self.assertEqual(row['status'],'Processing')
        self.assertIsNone(row['approval']);self.assertIsNone(row['finalFileUrl'])
        audit=list(self.db.data['requests/'+self.key+'/document_recoveries'].values())
        self.assertEqual(audit[0]['approval']['doctorId'],'doctor-a')
        self.assertEqual(self.action('recover',expectedRevision=previous_revision,reason='Stale retry').status_code,409)
        patient=self.call('patient-a','get','/requests/').json[0]
        self.assertNotIn('document_recoveries',patient)
        self.assertNotIn('signatureSnapshot',str(patient))
        self.assertEqual(self.action('release').status_code,409)
        self.assertEqual(self.action('prepare',fileUrl=self.document('new-draft.pdf'),doctorId='doctor-a').status_code,200)
        self.assertEqual(self.action('release').status_code,409)
        self.assertEqual(self.action('approve','doctor-a',fileUrl=self.document('new-final.pdf','doctor-a'),signedAcknowledged=True).status_code,200)
        self.assertEqual(self.action('release').status_code,200)
        self.assertEqual(self.action('recover',reason='Released files are immutable').status_code,409)

    def test_staff_can_recover_missing_draft_without_bypassing_available_reviewer(self):
        self.awaiting()
        self.assertEqual(self.action('recover',reason='Healthy draft').status_code,409)
        (Path(self.directory.name)/'draft.pdf').unlink()
        response=self.action('recover',reason='Draft disappeared')
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(self.db.data['requests'][self.key]['status'],'Processing')

    def test_record_copy_recovery_requires_new_preparation_before_release(self):
        self.create()
        self.db.data['requests'][self.key]['type']='Medical Records'
        self.action('start')
        self.assertEqual(self.action('prepare',fileUrl=self.document('copy.pdf')).status_code,200)
        (Path(self.directory.name)/'copy.pdf').unlink()
        self.assertEqual(self.action('recover',reason='Copy file missing').status_code,200)
        self.assertEqual(self.action('release').status_code,409)
        self.assertEqual(self.action('prepare',fileUrl=self.document('new-copy.pdf')).status_code,200)
        self.assertEqual(self.action('release').status_code,200)

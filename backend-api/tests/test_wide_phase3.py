"""Real versioned merge followed by queue, private draft and clinical boundaries."""
import copy
import unittest
from datetime import datetime, timezone
import test_phase1_access as fixture
from services.clinical_contract import patient_version, CLINIC_TZ


class WideIdentityTests(unittest.TestCase):
    setUp = fixture.Phase1AccessTests.setUp
    call = fixture.Phase1AccessTests.call

    def merge(self, **reviewed):
        return self.call('admin', 'post', '/patients/record-a/merge/target', json={
            'reason': 'Reviewed synthetic identity', 'reviewedPatient': reviewed,
            'expectedSourceVersion': patient_version(self.db.data['patients']['record-a']),
            'expectedTargetVersion': patient_version(self.db.data['patients']['target'])})

    def test_merge_cannot_reconcile_sex_without_a_separate_doctor_edit(self):
        self.db.data['patients']['record-a']['sexAtBirth'] = 'male'
        self.db.data['patients']['target'] = {'name': 'Synthetic target', 'sexAtBirth': 'female'}
        self.assertEqual(self.merge(sexAtBirth='male').status_code, 403)
        self.assertEqual(self.db.data['patients']['target']['sexAtBirth'], 'female')
        version = patient_version(self.db.data['patients']['target'])
        changed = self.call('doctor-a', 'put', '/patients/target', json={'sexAtBirth': 'male', 'expectedVersion': version})
        self.assertEqual(changed.status_code, 200, changed.json)
        self.assertEqual(self.merge().status_code, 200)

    def test_merged_queue_preserves_private_draft_and_revision_fence(self):
        today = datetime.now(CLINIC_TZ).date().isoformat()
        self.db.data['appointments'] = {'kept': {'patientId': 'record-a', 'doctorId': 'doctor-a', 'date': today, 'time': '10:00', 'status': 'confirmed'}}
        self.db.data['patients']['target'] = {'name': 'Synthetic canonical'}
        saved = self.call('doctor-a', 'put', '/patients/record-a/draft', json={'expectedRevision': 0, 'formData': {'appointmentId': 'kept', 'subjective': 'Private retained note'}})
        self.assertEqual(saved.status_code, 200, saved.json)
        self.assertEqual(self.merge().status_code, 200)
        original = copy.deepcopy(self.db.data['appointments']['kept'])
        queue = self.call('doctor-a', 'get', '/consultations/queue')
        self.assertEqual(queue.status_code, 200, queue.json)
        self.assertEqual(queue.json['appointments'][0]['patientId'], 'target')
        self.assertEqual(queue.json['drafts'][0]['patientId'], 'target')
        self.assertTrue(queue.json['drafts'][0]['canResume'])
        self.assertNotIn('Private retained note', str(queue.json))
        restored = self.call('doctor-a', 'get', '/patients/target/draft')
        self.assertEqual(restored.json['draft']['formData']['subjective'], 'Private retained note')
        self.assertEqual(self.call('doctor-b', 'get', '/patients/target/draft').json['draft'], None)
        changed = self.call('doctor-a', 'put', '/patients/target/draft', json={'expectedRevision': 1, 'formData': {'appointmentId': 'kept', 'subjective': 'Updated private note'}})
        self.assertEqual(changed.status_code, 200, changed.json)
        self.assertEqual(self.call('doctor-a', 'put', '/patients/record-a/draft', json={'expectedRevision': 1, 'formData': {'subjective': 'stale'}}).status_code, 409)
        self.assertEqual(self.db.data['appointments']['kept'], original)

    def test_merged_draft_collision_is_explicit_and_preserves_both_notes(self):
        self.db.data['patients']['target'] = {'name': 'Synthetic canonical'}
        for pid in ('record-a', 'target'):
            self.assertEqual(self.call('doctor-a', 'put', '/patients/' + pid + '/draft', json={'expectedRevision': 0, 'formData': {'subjective': 'Private ' + pid}}).status_code, 200)
        self.assertEqual(self.merge().status_code, 200)
        before = copy.deepcopy(self.db.data['clinical_drafts'])
        self.assertEqual(self.call('doctor-a', 'get', '/patients/target/draft').status_code, 409)
        self.assertEqual(self.call('doctor-a', 'delete', '/patients/target/draft?expectedRevision=1').status_code, 409)
        self.assertEqual(self.db.data['clinical_drafts'], before)
        queue = self.call('doctor-a', 'get', '/consultations/queue')
        self.assertTrue(all(not row['canResume'] for row in queue.json['drafts']))


if __name__ == '__main__':
    unittest.main()

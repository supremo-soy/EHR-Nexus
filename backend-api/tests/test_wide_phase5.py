"""Scoped queue continuation survives unrelated history and private draft pages."""
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import test_phase1_access as fixture
from test_worklist_pages import Query
from services.consultation_queue import consultation_queue
from services.clinical_contract import ClinicalError


class WideQueueTests(unittest.TestCase):
    def setUp(self):
        self.flow = fixture.Phase1AccessTests()
        self.flow.setUp()
        self.addCleanup(self.flow.doCleanups)
        self.db = self.flow.db
        original = self.db.collection
        query_patch = patch.object(self.db, 'collection', side_effect=lambda name: Query(self.db, name, original))
        query_patch.start()
        self.addCleanup(query_patch.stop)
        self.now = datetime(2026, 10, 26, 1, tzinfo=timezone.utc)
        self.actor = {'uid': 'doctor-a', 'role': 'Doctor'}

    def collect(self, size=3):
        params = {'pageSize': size}
        pages = []
        for _ in range(100):
            result = consultation_queue(self.db, self.actor, self.now, params)
            self.assertLessEqual(result['scanned'], 300)
            self.assertEqual(result['countScope'], 'current-page')
            pages.append(result)
            if not result['hasMore']:
                return pages
            self.assertNotEqual(result['nextCursor'], params.get('cursor'))
            params['cursor'] = result['nextCursor']
        self.fail('Queue continuation failed to terminate')

    def test_current_day_first_then_all_legacy_and_owned_drafts(self):
        self.db.data['appointments'] = {f'a-{i:04}': {'date': '2020-01-01', 'doctorId': 'doctor-b', 'status': 'completed'} for i in range(1200)}
        for i in range(8):
            self.db.data['appointments'][f'z-own-{i}'] = {'patientId': 'record-a', 'doctorId': 'doctor-a', 'date': '2026-10-26', 'status': 'confirmed'}
        self.db.data['appointments']['z-legacy'] = {'patientId': 'record-a', 'doctorId': 'doctor-a', 'date': 'October 26, 2026', 'status': 'Approved'}
        self.db.data['appointments']['z-unassigned'] = {'patientId': 'record-a', 'date': '2026-10-26', 'status': 'pending'}
        self.db.data['appointments']['z-closed'] = {'patientId': 'record-a', 'doctorId': 'doctor-a', 'date': '2026-10-26', 'status': 'completed'}
        self.db.data['clinical_drafts'] = {'own': {'ownerId': 'doctor-a', 'patientId': 'record-a', 'formData': {'subjective': 'Synthetic private clinical note'}, 'expiresAt': self.now+timedelta(days=1)}, 'other': {'ownerId': 'doctor-b', 'patientId': 'record-b', 'formData': {'subjective': 'other secret'}, 'expiresAt': self.now+timedelta(days=1)}}
        pages = self.collect()
        ids = [row['id'] for page in pages for row in page['appointments']]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(ids), {f'z-own-{i}' for i in range(8)} | {'z-unassigned', 'z-legacy'})
        self.assertEqual(sum(page['completedToday'] for page in pages), 1)
        self.assertEqual(sum(len(page['drafts']) for page in pages), 1)
        self.assertNotIn('Synthetic private clinical note', str(pages))
        self.assertNotIn('other secret', str(pages))
        self.assertTrue(pages[0]['appointments'])

    def test_scope_and_day_changes_reject_old_cursor(self):
        self.db.data['appointments'] = {str(i): {'patientId': 'record-a', 'doctorId': 'doctor-a', 'date': '2026-10-26', 'status': 'confirmed'} for i in range(3)}
        first = consultation_queue(self.db, self.actor, self.now, {'pageSize': 1})
        for actor, now in [({'uid': 'doctor-b', 'role': 'Doctor'}, self.now), (self.actor, self.now+timedelta(days=1)), ({'uid': 'doctor-a', 'role': 'Administrator'}, self.now)]:
            with self.assertRaises(ClinicalError):
                consultation_queue(self.db, actor, now, {'cursor': first['nextCursor']})

    def test_merged_draft_collision_on_another_page_stays_blocked(self):
        from routes.drafts import draft_key
        self.db.data['patients']['record-a']['mergedInto'] = 'record-b'
        self.db.data['patients']['record-b']['mergedFrom'] = ['record-a']
        self.db.data['appointments'] = {}
        self.db.data['clinical_drafts'] = {draft_key('doctor-a', pid): {'ownerId': 'doctor-a', 'patientId': pid, 'formData': {'subjective': 'Synthetic private clinical note'}, 'expiresAt': self.now+timedelta(days=1)} for pid in ('record-a', 'record-b')}
        rows = [row for page in self.collect(size=1) for row in page['drafts']]
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(not row['canResume'] for row in rows))


if __name__ == '__main__':
    unittest.main()

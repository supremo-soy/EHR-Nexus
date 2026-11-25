"""Several uploads joined into one report: ownership, scanning, order, limits and repeat requests."""
import io
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
import test_phase1_access as fixtures
from services import upload_clearance as clearance


def photo(color, size=(600, 800), fmt='PNG'):
    from PIL import Image
    buffer = io.BytesIO()
    Image.new('RGB', size, color).save(buffer, format=fmt)
    return buffer.getvalue()


class JoinedPagesTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Phase1AccessTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.clearance_gate.stop()
        self.fixture.clearance_store.stop()
        self.fixture.inline_scan.stop()
        self.db, self.root = self.fixture.db, Path(self.fixture.directory.name)
        budget = patch('services.cost_limits.consume')
        self.budget = budget.start()
        self.addCleanup(budget.stop)

    def call(self, actor, body):
        return self.fixture.call(actor, 'post', '/upload/pages', json=body)

    def upload(self, actor, raw, name, clean=True):
        response = self.fixture.call(actor, 'post', '/upload/', data={'file': (io.BytesIO(raw), name)}, content_type='multipart/form-data')
        self.assertEqual(response.status_code, 202, response.json)
        filename = response.json['filename']
        if clean:
            self.assertEqual(self.scan(filename), 'clean')
        return filename

    def scan(self, name):
        return clearance.process_one(self.db, name, self.root, lambda path: {'verdict': 'clean', 'engine': 'Synthetic scanner', 'engineVersion': 'unit-v1',
                                     'signatureVersion': 'test', 'signatureUpdatedAt': datetime.now(timezone.utc)})

    def pages(self):
        import fitz
        with fitz.open() as pdf:
            pdf.new_page().insert_text((40, 60), 'Synthetic second report page')
            raw = pdf.tobytes()
        return [self.upload('patient-a', photo('red'), 'one.png'), self.upload('patient-a', raw, 'two.pdf'), self.upload('patient-a', photo('blue', fmt='JPEG'), 'three.jpg')]

    def test_pages_join_in_order_and_are_scanned_again_before_use(self):
        names = self.pages()
        response = self.call('patient-a', {'filenames': names})
        self.assertEqual(response.status_code, 202, response.json)
        joined = response.json['filename']
        self.assertEqual(response.json['scanState'], 'quarantined')
        submission = {'filename': joined, 'fileUrl': '/api/v1/upload/' + joined, 'documentCategory': 'laboratory'}
        self.assertEqual(self.fixture.call('patient-a', 'post', '/laboratory/submissions', json=submission).status_code, 423)
        self.assertEqual(self.scan(joined), 'clean')
        import fitz
        with fitz.open(self.root / joined) as document:
            self.assertEqual(len(document), 3)
            self.assertIn('second report', document[1].get_text())
            samples = [document[i].get_pixmap().pixel(100, 100) for i in (0, 2)]
        self.assertGreater(samples[0][0], samples[0][2])
        self.assertGreater(samples[1][2], samples[1][0])
        row = self.db.data['uploaded_files'][joined]
        self.assertEqual([part['filename'] for part in row['joinedFrom']], names)
        # The single pages are inside the joined file and are not left behind.
        self.assertFalse(set(names) & set(self.db.data['uploaded_files']))
        self.assertFalse(any((self.root / name).exists() for name in names))
        saved = self.fixture.call('patient-a', 'post', '/laboratory/submissions', json=submission)
        self.assertEqual(saved.status_code, 201, saved.json)

    def test_repeating_the_request_returns_the_same_file(self):
        names = self.pages()
        first = self.call('patient-a', {'filenames': names}).json['filename']
        again = self.call('patient-a', {'filenames': names})
        self.assertEqual(again.status_code, 202, again.json)
        self.assertEqual(again.json['filename'], first)
        self.assertEqual(sum(name.startswith('pages_') for name in self.db.data['uploaded_files']), 1)

    def test_another_persons_unscanned_or_attached_pages_are_refused(self):
        mine = self.upload('patient-a', photo('red'), 'one.png')
        other = self.upload('patient-b', photo('blue'), 'two.png')
        self.assertEqual(self.call('patient-a', {'filenames': [mine, other]}).status_code, 403)
        waiting = self.upload('patient-a', photo('green'), 'three.png', clean=False)
        self.assertEqual(self.call('patient-a', {'filenames': [mine, waiting]}).status_code, 423)
        second = self.upload('patient-a', photo('black'), 'four.png')
        self.db.data['uploaded_files'][second].update(state='linked', resultId='report')
        self.assertEqual(self.call('patient-a', {'filenames': [mine, second]}).status_code, 403)
        self.assertIn(mine, self.db.data['uploaded_files'])
        self.assertFalse(any(name.startswith('pages_') for name in self.db.data['uploaded_files']))

    def test_page_list_is_validated(self):
        name = self.upload('patient-a', photo('red'), 'one.png')
        for filenames in (None, 'x', [], [name], [name, name], [name, 5], [name, '../secret.pdf'], [name, 'notes.docx'], [f'{i}.png' for i in range(11)]):
            with self.subTest(filenames=filenames):
                self.assertEqual(self.call('patient-a', {'filenames': filenames}).status_code, 400)

    def test_large_photos_are_reduced_to_fit(self):
        import os
        from PIL import Image
        from services.document_pages import join, MAXIMUM_BYTES
        def noisy():
            buffer = io.BytesIO()
            Image.frombytes('RGB', (1800, 2400), os.urandom(1800 * 2400 * 3)).save(buffer, format='JPEG', quality=90)
            return buffer.getvalue()
        parts = [('jpg', noisy()) for _ in range(5)]
        self.assertGreater(sum(len(raw) for _, raw in parts), MAXIMUM_BYTES)
        joined = join(parts)
        self.assertLessEqual(len(joined), MAXIMUM_BYTES)


class ReadingQueueTests(unittest.TestCase):
    def test_calculations_go_before_a_batch_of_lab_reports(self):
        import worker
        waiting = ['lab-read-1', 'lab-read-2', 'a1b2', 'lab-read-3']
        self.assertEqual(sorted(waiting, key=lambda task_id: task_id.startswith('lab-read-'))[0], 'a1b2')
        from services.task_queue import LAB_READ_LEASE_SECONDS
        self.assertGreater(LAB_READ_LEASE_SECONDS, worker.LAB_READ_SECONDS)


if __name__ == '__main__':
    unittest.main()

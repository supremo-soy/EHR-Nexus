"""Medical certificates and referrals keep the doctor's history whole."""
import unittest

import test_phase1_access  # noqa: F401  (sets up the backend import path)
from services.request_drafts import _short


class CertificateTextTests(unittest.TestCase):
    def test_a_long_multi_paragraph_history_is_printed_in_full(self):
        history = ('The patient has history of wading in floodwaters last November 5, 2025.\n\n'
                   '3 days PTA, the patient noted onset of on and off undocumented fever associated with headache. ' * 4
                   + '\n\nHours PTA, the patient symptoms persisted with 1 episode of vomiting.')
        self.assertGreater(len(history), 600)
        self.assertEqual(_short(history), history)

    def test_an_over_long_history_ends_at_a_full_sentence(self):
        text = 'Fever for three days. ' * 200
        clipped = _short(text)
        self.assertLessEqual(len(clipped), 3000)
        self.assertTrue(clipped.endswith('days.'))
        self.assertNotIn('...', clipped)


if __name__ == '__main__':
    unittest.main()

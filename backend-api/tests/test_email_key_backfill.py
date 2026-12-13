"""The one-time emailKey backfill only adds missing or out-of-step keys."""
import importlib.util
import unittest
from pathlib import Path

import test_phase1_access  # noqa: F401  (sets up the backend import path)

spec = importlib.util.spec_from_file_location('backfill', Path(__file__).resolve().parents[1] / 'scripts' / 'backfill_email_keys.py')
backfill = importlib.util.module_from_spec(spec); spec.loader.exec_module(backfill)


class BackfillTests(unittest.TestCase):
    def test_only_records_needing_a_key_are_planned(self):
        rows = [('a', {'email': 'Juan@Mail.com'}), ('b', {'email': 'ok@x.test', 'emailKey': 'ok@x.test'}),
                ('c', {'email': ''}), ('d', {'email': 'New@X.test', 'emailKey': 'old@x.test'})]
        self.assertEqual(backfill.plan(rows), [('a', 'juan@mail.com'), ('d', 'new@x.test')])


if __name__ == '__main__':
    unittest.main()

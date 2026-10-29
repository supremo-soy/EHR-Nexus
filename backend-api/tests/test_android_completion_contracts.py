"""Shared native history request fixture against the actual guarded API."""
import json
from pathlib import Path
from urllib.parse import urlencode
import unittest
import test_phase1_access as fixture


class AndroidPageContracts(unittest.TestCase):
    setUp = fixture.Phase1AccessTests.setUp
    call = fixture.Phase1AccessTests.call

    def test_history_query_from_native_fixture_uses_the_supported_bound(self):
        root = Path(__file__).resolve().parents[2]
        contract = json.loads((root/'security-tests/fixtures/android-history-contract.json').read_text(encoding='utf-8'))
        response = self.call('doctor-a', 'get', contract['path']+'?'+urlencode(contract['query']))
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['pageSize'], contract['expectedPageSize'])
        self.assertEqual(self.call('doctor-a', 'get', contract['path']+'?paging=cursor&pageSize=100').status_code, 400)


if __name__ == '__main__':
    unittest.main()

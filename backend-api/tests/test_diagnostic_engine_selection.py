"""The research engine is chosen only for local work, and a missing or failing one falls back to the original engine."""
import unittest
from unittest.mock import patch
from services.ai import ai_client, diagnostic_engine


class EngineSelectionTests(unittest.TestCase):
    def selected(self, **env):
        with patch.dict('os.environ', env, clear=False):
            for key in ('APP_ENV', 'NEXUS_LOCAL_LAUNCH', 'EHR_DIAGNOSTIC_ENGINE'):
                if key not in env:
                    __import__('os').environ.pop(key, None)
            with patch.object(diagnostic_engine, 'codex_available', return_value=True):
                return diagnostic_engine.selected_engine()

    def test_only_local_work_defaults_to_codex(self):
        self.assertEqual(self.selected(APP_ENV='development'), 'codex')
        self.assertEqual(self.selected(NEXUS_LOCAL_LAUNCH='1'), 'codex')
        self.assertEqual(self.selected(APP_ENV='production', NEXUS_LOCAL_LAUNCH='1'), 'original')
        self.assertEqual(self.selected(), 'original')

    def test_missing_codex_folder_uses_the_original_engine(self):
        with patch.dict('os.environ', {'EHR_DIAGNOSTIC_ENGINE': 'codex'}), patch.object(diagnostic_engine, 'codex_available', return_value=False):
            self.assertEqual(diagnostic_engine.selected_engine(), 'original')

    def test_a_failing_codex_engine_falls_back(self):
        broken = type('Broken', (), {'correlate_diagnostics': staticmethod(lambda *a: 1 / 0), 'generate_suggestion': staticmethod(lambda *a: 1 / 0)})
        with patch.object(diagnostic_engine, 'selected_engine', return_value='codex'), patch.object(diagnostic_engine, 'codex_correlator', return_value=broken), \
                patch.object(ai_client, 'local_correlate', return_value=[{'diagnosis': 'Synthetic'}]), \
                patch.object(ai_client, 'local_generate_suggestion', return_value='fallback'), patch.object(ai_client, '_post_json', side_effect=RuntimeError):
            rows = ai_client.correlate_diagnostics({}, [], {})
            self.assertEqual(rows[0]['provenance']['fallbackReason'], 'codex-engine-failed')
            self.assertEqual(ai_client.generate_suggestion('assessment', {}, {}), 'fallback')


if __name__ == '__main__':
    unittest.main()

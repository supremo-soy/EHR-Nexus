"""Synthetic behavior tests; do not establish clinical diagnostic performance."""
import copy
import unittest
from unittest.mock import patch
from clinical_core.nlp import extract_findings, extract_symptoms, summarize_notes, finding_map
from clinical_core.input_validation import vital_issues
from clinical_core.correlator import correlate_diagnostics


class FindingTests(unittest.TestCase):
    def mentions(self, text):
        return extract_findings(text, {'fever': ['fever', 'pyrexia'], 'cough': ['cough'], 'diabetes': ['diabetes'], 'pneumonia': ['pneumonia']})

    def test_negation_scope_and_lists(self):
        for sentence in ('No fever or cough.', 'Denies fever and cough.', 'Without fever, cough.'):
            self.assertTrue(all(f['assertion'] == 'negated' for f in self.mentions(sentence)))
        for sentence in ('No fever. Cough today.', 'No fever but cough today.', 'Denies fever, reports cough.'):
            rows = self.mentions(sentence)
            self.assertEqual([(r['concept'], r['assertion']) for r in rows], [('fever', 'negated'), ('cough', 'affirmed')])

    def test_time_family_uncertainty_and_boundaries(self):
        rows = self.mentions('Cough today; fever resolved last week. Mother has diabetes. Possible pneumonia.')
        self.assertEqual(rows[0]['temporality'], 'current')
        self.assertEqual(rows[1]['temporality'], 'historical')
        self.assertEqual(rows[2]['experiencer'], 'family')
        self.assertEqual(rows[3]['assertion'], 'uncertain')
        self.assertEqual(self.mentions('Cannot rule out pneumonia.')[0]['assertion'], 'uncertain')
        self.assertEqual(self.mentions('feverish coughing'), [])
        self.assertEqual(self.mentions('Pyrexia')[0]['concept'], 'fever')
        self.assertEqual(extract_symptoms('Temp 37 C')['Fever'], 0)

    def test_conflicts_and_source_survive(self):
        rows = self.mentions('<p>No fever.</p><p>Fever today.</p>')
        self.assertTrue(all(r['conflicting'] for r in rows))
        self.assertEqual(rows[0]['sourceText'], 'No fever')
        self.assertEqual(extract_symptoms('No fever. Fever today.')['Fever'], 0)

    def test_summary_does_not_invent_or_invert_findings(self):
        result = summarize_notes([{'soap': {'subjective': 'Denies fever. Mother has cough.', 'assessment': '<p>Recorded assessment</p>'}}])[0]
        self.assertIn('No affirmed current findings extracted', result['summary'])
        self.assertNotIn('Presented with', result['summary'])
        self.assertIn('Recorded assessment', result['summary'])
        self.assertEqual(len(result['findings']), 2)

    def test_correlator_uses_findings_and_keeps_assessment_separate(self):
        class Loader:
            disease_symptoms = {'Synthetic': ['fever', 'pyrexia', 'cough']}
            model_version = 'none'
            disabled_reason = 'test'
            def load_models(self): return False
        with patch('clinical_core.correlator.ModelLoader', return_value=Loader()):
            for current in ({'subjective':'Mother has fever.'}, {'subjective':'Possible fever.'}, {'subjective':'Fever resolved last week.'}, {'assessment':'fever'}, {'subjective':'No fever.', 'objective':'Fever today.'}):
                self.assertIsNone(correlate_diagnostics({}, [], current)[0]['rankingScore'])
            result = correlate_diagnostics({}, [], {'subjective':'Pyrexia and fever. Cough today.'})[0]
            # Evidence engine v4: knowledge-base weights, not the patched keyword rules.
            self.assertGreater(result['rankingScore'], 0)
            self.assertIn('Fever', result['matches']); self.assertIn('Cough', result['matches'])
            self.assertEqual(result['evidence']['independentGroups'].count('fever'), 1)  # pyrexia and fever count once
            self.assertTrue(result['findingEvidence'])
            self.assertEqual(result['provenance']['nlpVersion'], '3.0.0')


class InputTests(unittest.TestCase):
    def test_valid_missing_and_unit_equivalence(self):
        for data in ({}, {'temp':'', 'hr':None}, {'temp':37}, {'temp':98.6,'temperatureUnit':'F'}, {'temp':{'value':98.6,'unit':'F'}}, {'bp':'120/80','rr':'16 breaths/min','spo2':'98%'}):
            before = copy.deepcopy(data)
            self.assertEqual(vital_issues(data), [], data)
            self.assertEqual(before, data)

    def test_all_errors_name_the_field_and_do_not_echo_payload(self):
        rows = vital_issues({'temp':98.6,'rr':0,'spo2':110,'bp':'bad-private-value','hr':True})
        self.assertEqual({r['field'] for r in rows}, {'temp','rr','spo2','bp','hr'})
        self.assertNotIn('bad-private-value', str(rows))
        for data in ({'hr':float('nan')}, {'temp':'37 bananas'}, {'spo2Scale':True}, {'isPregnant':'false'}):
            self.assertTrue(vital_issues(data))

    def test_shared_core_rejects_bad_measurements_before_model(self):
        with self.assertRaisesRegex(ValueError, 'Temperature'):
            correlate_diagnostics({}, [], {'temp':98.6})


if __name__ == '__main__':
    unittest.main()

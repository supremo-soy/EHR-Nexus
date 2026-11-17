"""Evidence engine v4: measured findings, scoring rules and shadow integration."""
import unittest

from clinical_core.measured_findings import vital_findings, lab_findings
from clinical_core.evidence_engine import rank, score_conditions, load_knowledge
from clinical_core.correlator import correlate_diagnostics

PATIENT = {'id': 'p1', 'age': 40, 'sexAtBirth': 'female', 'isPregnant': False}


def names(result):
    return [s['name'] for s in result['suggestions'] if not s['cantMiss']]


class MeasuredFindingTests(unittest.TestCase):
    def test_vital_signs_become_findings_only_when_abnormal(self):
        concepts = {f['concept'] for f in vital_findings({'bp': '182/112', 'temp': '39.2', 'hr': 110, 'rr': 26, 'spo2': 92})}
        self.assertEqual(concepts, {'measured fever', 'fast heart rate', 'fast breathing', 'low oxygen saturation',
                                    'severely high blood pressure', 'high blood pressure reading'})
        self.assertEqual(vital_findings({'bp': '118/76', 'temp': '98.6F', 'hr': 72}), [])
        self.assertEqual(vital_findings({'bp': 'not a reading', 'temp': 'hot'}), [])

    def test_fahrenheit_is_converted(self):
        self.assertEqual([f['concept'] for f in vital_findings({'temp': '102 F'})], ['measured fever'])

    def test_lab_units_and_sex_specific_hemoglobin(self):
        labs = [{'id': 'L1', 'biomarkers': [{'name': 'Hemoglobin', 'value': 125, 'unit': 'g/L'}]}]
        self.assertEqual([f['concept'] for f in lab_findings(labs, 'male')], ['low hemoglobin'])
        self.assertEqual(lab_findings(labs, 'female'), [])
        creatinine = [{'id': 'L2', 'biomarkers': [{'name': 'Creatinine', 'value': 150, 'unit': 'umol/L'}]}]
        self.assertEqual([f['concept'] for f in lab_findings(creatinine)], ['raised creatinine'])

    def test_lab_finding_cites_value_report_and_threshold(self):
        found = lab_findings([{'id': 'R9', 'biomarkers': [{'name': 'Platelets (PLT)', 'value': 85, 'unit': 'x10^9/L'}]}])
        self.assertIn('85', found[0]['sourceText'])
        self.assertIn('report R9', found[0]['sourceText'])
        self.assertIn('< 150', found[0]['sourceText'])


class RankingTests(unittest.TestCase):
    def test_heart_attack_ranks_first_for_classic_description(self):
        result = rank(PATIENT, {'subjective': 'Crushing chest pain radiating to the left arm, sweating a lot, nauseous.',
                                'vitals': {'hr': 110}}, [])
        self.assertEqual(names(result)[0], 'Possible NSTEMI / STEMI')

    def test_high_blood_pressure_from_vitals_alone(self):
        result = rank(PATIENT, {'subjective': 'Headache since morning.', 'vitals': {'bp': '182/112'}}, [])
        self.assertEqual(names(result)[0], 'Hypertension')

    def test_lab_value_drives_anemia(self):
        labs = [{'id': 'L1', 'biomarkers': [{'name': 'Hemoglobin (Hgb)', 'value': 7.9, 'unit': 'g/dL'}]}]
        self.assertEqual(names(rank(PATIENT, {'subjective': 'Feels tired.'}, labs))[0], 'Anemia')

    def test_negated_findings_do_not_count_as_present(self):
        found = rank(PATIENT, {'subjective': 'Denies chest pain. No fever.'}, [])['findings']
        self.assertTrue(all(f['assertion'] == 'negated' for f in found if f['concept'] in ('chest pain', 'fever')))

    def test_insufficient_evidence_abstains(self):
        result = rank(PATIENT, {'subjective': 'Follow-up visit, feels well.'}, [])
        self.assertTrue(result['abstained'])
        self.assertEqual(names(result), [])

    def test_known_condition_alone_is_not_suggested(self):
        result = rank(PATIENT, {'subjective': 'Known diabetic, here for medication refill.'}, [])
        self.assertNotIn('Type 2 Diabetes Mellitus', names(result))
        self.assertIn('Type 2 Diabetes Mellitus', result['knownConditions'])

    def test_same_fact_counts_once(self):
        knowledge = load_knowledge()
        one = {r['name']: r['evidence'] for r in score_conditions(rank(PATIENT, {'subjective': 'Fever and cough.'}, [])['findings'], knowledge)}
        both = {r['name']: r['evidence'] for r in score_conditions(
            rank(PATIENT, {'subjective': 'Fever and cough.', 'vitals': {'temp': '38.9'}}, [])['findings'], knowledge)}
        # A measured fever on top of a written fever must not double the fever weight for any condition.
        weights = knowledge['conditions']['Influenza']['weights']
        self.assertLessEqual(both['Influenza'] - one['Influenza'],
                             max(0, weights['measured fever']['present'] - weights['fever']['present']) + 1e-6)

    def test_dengue_warning_signs_are_reported(self):
        labs = [{'id': 'L1', 'biomarkers': [{'name': 'Platelets (PLT)', 'value': 60, 'unit': 'x10^9/L'}]}]
        result = rank(PATIENT, {'subjective': 'Fever for 3 days with pain behind the eyes, joint pains and vomiting.',
                                'vitals': {'temp': '38.8'}}, labs)
        dengue = next(s for s in result['suggestions'] if s['name'] == 'Dengue')
        self.assertIn('Vomiting', dengue['warningSigns'])
        self.assertIn('Low platelet count', dengue['warningSigns'])

    def test_results_never_carry_probabilities(self):
        result = rank(PATIENT, {'subjective': 'Productive cough, fever and chills.', 'vitals': {'spo2': 91}}, [])
        self.assertNotIn('probability', str(result['suggestions']).lower())
        self.assertIn('not a probability', result['limitation'])


class LiveIntegrationTests(unittest.TestCase):
    def test_live_output_uses_v4_and_records_previous_engine(self):
        current = {'subjective': 'Crushing chest pain radiating to the left arm, sweating, nausea.'}
        output = correlate_diagnostics(PATIENT, [], current)
        self.assertEqual(output[0]['condition'], 'Consider: Possible NSTEMI / STEMI')
        self.assertEqual(output[0]['provenance']['engineVersion'], '4.0.0')
        self.assertIn('suggestions', output[0]['provenance']['previousEngine'])
        self.assertIsNone(output[0]['probability'])

    def test_vitals_and_labs_reach_the_live_output(self):
        current = {'subjective': 'Feels tired.', 'clinicalContext': {'patientIds': ['p1'], 'laboratories': [
            {'id': 'L1', 'state': 'verified', 'patientId': 'p1',
             'biomarkers': [{'name': 'Hemoglobin (Hgb)', 'value': 7.9, 'unit': 'g/dL', 'status': 'low'}]}]}}
        output = correlate_diagnostics(PATIENT, [], current)
        self.assertEqual(output[0]['condition'], 'Consider: Anemia')
        self.assertTrue(output[0]['xaiBreakdown']['labEvidence'])

    def test_unverified_labs_are_ignored(self):
        current = {'subjective': 'Feels tired.', 'clinicalContext': {'patientIds': ['p1'], 'laboratories': [
            {'id': 'L1', 'state': 'submitted', 'patientId': 'p1',
             'biomarkers': [{'name': 'Hemoglobin (Hgb)', 'value': 7.9, 'unit': 'g/dL', 'status': 'low'}]}]}}
        output = correlate_diagnostics(PATIENT, [], current)
        self.assertNotEqual(output[0]['condition'], 'Consider: Anemia')

    def test_minors_and_pregnancy_still_abstain(self):
        current = {'subjective': 'Crushing chest pain radiating to the left arm, sweating, nausea.'}
        for patient in ({**PATIENT, 'age': 12}, {**PATIENT, 'isPregnant': True}):
            self.assertIsNone(correlate_diagnostics(patient, [], current)[0]['rankingScore'])

if __name__ == '__main__':
    unittest.main()

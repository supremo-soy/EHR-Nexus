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


class ResearchConditionTests(unittest.TestCase):
    def test_exposure_in_the_past_still_counts(self):
        result = rank(PATIENT, {'subjective': 'Fever for 4 days with calf pain and chills. Waded in floodwater last week.',
                                'objective': 'Conjunctival suffusion.', 'vitals': {'temp': '38.9'}}, [])
        self.assertEqual(names(result)[0], 'Leptospirosis')

    def test_flood_exposure_is_required_for_leptospirosis(self):
        result = rank(PATIENT, {'subjective': 'Fever with calf pain and chills.', 'vitals': {'temp': '38.9'}}, [])
        self.assertNotIn('Leptospirosis', names(result))

    def test_plural_and_specific_headache_wording(self):
        migraine = rank(PATIENT, {'subjective': 'Recurrent throbbing one-sided headaches with nausea and photophobia.'}, [])
        self.assertEqual(names(migraine)[0], 'Migraine')
        tension = rank(PATIENT, {'subjective': 'Pressing headache like a tight band on both sides of the head. Neck tightness.'}, [])
        self.assertEqual(names(tension)[0], 'Tension-type Headache')

    def test_specific_finding_also_counts_as_general(self):
        concepts = {f['concept'] for f in rank(PATIENT, {'subjective': 'Crushing chest pain.'}, [])['findings']}
        self.assertTrue({'heavy chest pain', 'chest pain'} <= concepts)

    def test_suicidal_thoughts_raise_a_warning(self):
        result = rank(PATIENT, {'subjective': 'Low mood and loss of interest for months, poor sleep, has thoughts of self-harm.'}, [])
        depression = next(s for s in result['suggestions'] if s['name'] == 'Depression')
        self.assertIn('Thoughts of death or self-harm', depression['warningSigns'])

    def test_uric_acid_and_prediabetes_labs(self):
        gout = rank(PATIENT, {'subjective': 'Sudden pain in the big toe.', 'objective': 'Swollen red hot joint.'},
                    [{'id': 'L1', 'biomarkers': [{'name': 'Uric Acid', 'value': 9.1, 'unit': 'mg/dL'}]}])
        self.assertEqual(names(gout)[0], 'Gout')
        pre = rank(PATIENT, {'subjective': 'Routine check-up.'},
                   [{'id': 'L2', 'biomarkers': [{'name': 'Hemoglobin A1c (HbA1c)', 'value': 6.1, 'unit': '%'}]}])
        self.assertEqual(names(pre), ['Prediabetes'])


class RecommendedTestTests(unittest.TestCase):
    def dengue(self, labs):
        current = {'subjective': 'Fever for 3 days with pain behind the eyes, joint pains and rash.', 'vitals': {'temp': '38.8'},
                   'clinicalContext': {'patientIds': ['p1'], 'laboratories': labs}}
        return next(c for c in correlate_diagnostics(PATIENT, [], current) if c['condition'] == 'Consider: Dengue')

    def test_dengue_suggests_cbc_and_ns1_with_source(self):
        dengue = self.dengue([])
        self.assertEqual(dengue['recommendedLabs'], ['Complete blood count (CBC) with platelets', 'Dengue NS1 antigen or NS1/IgM/IgG rapid test'])
        self.assertIn('PH Dengue CPG 2023', dengue['testsSource'])

    def test_verified_result_on_file_is_not_suggested_again(self):
        dengue = self.dengue([{'id': 'R7', 'state': 'verified', 'patientId': 'p1',
                               'biomarkers': [{'name': 'Platelets (PLT)', 'value': 95, 'unit': 'x10^9/L'}]}])
        self.assertNotIn('Complete blood count (CBC) with platelets', dengue['recommendedLabs'])
        on_file = [t for t in dengue['recommendedTests'] if t['status'] == 'on-file']
        self.assertEqual((on_file[0]['test'], on_file[0]['reportId']), ('cbc', 'R7'))

    def test_unverified_result_does_not_count_as_on_file(self):
        dengue = self.dengue([{'id': 'R8', 'state': 'submitted', 'patientId': 'p1',
                               'biomarkers': [{'name': 'Platelets (PLT)', 'value': 95, 'unit': 'x10^9/L'}]}])
        self.assertIn('Complete blood count (CBC) with platelets', dengue['recommendedLabs'])

    def test_clinical_diagnosis_gets_a_note_not_tests(self):
        output = correlate_diagnostics(PATIENT, [], {'subjective': 'Runny nose, sore throat and mild cough for 2 days.'})
        urti = next(c for c in output if c['condition'] == 'Consider: URTI')
        self.assertEqual(urti['recommendedLabs'], [])
        self.assertIn('routine tests are not needed', urti['testsNote'])

    def test_medicines_are_never_recommended(self):
        output = correlate_diagnostics(PATIENT, [], {'subjective': 'Productive cough, fever and chills.', 'vitals': {'spo2': 91}})
        self.assertTrue(all(c['recommendedMeds'] == [] for c in output))

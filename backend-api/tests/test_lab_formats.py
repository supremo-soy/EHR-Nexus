"""Document reader: urinalysis, fecalysis, serology, PH units, dual units and dated columns."""
import unittest

from clinical_core.ocr import parse_and_extract_lab_document as parse, accept_single_reading, accept_readings
from clinical_core.measured_findings import lab_findings


def accepted(text):
    rows, held = accept_single_reading(parse(text))
    return {row['name']: row for row in rows}, held


def values(text):
    return {name: row['value'] for name, row in accepted(text)[0].items()}


URINALYSIS = """ROUTINE URINALYSIS
Color: Light Yellow
Transparency: Slightly Turbid
pH: 6.0
Specific Gravity: 1.015
Protein: Trace
Glucose: Negative
Nitrite: Positive
Pus cells: 10-15 /hpf 0-5
RBC: 0-2 /hpf 0-2
Epithelial cells: Few
Bacteria: Moderate
"""


class UnitTests(unittest.TestCase):
    def test_hematocrit_in_litres_per_litre(self):
        rows, _ = accepted('Hematocrit 0.41 L/L 0.37-0.47')
        self.assertEqual((rows['Hematocrit (Hct)']['value'], rows['Hematocrit (Hct)']['unit']), (0.41, 'L/L'))

    def test_differential_fractions_need_a_matching_range(self):
        rows, held = accepted('Neutrophils 0.65 0.50-0.70\nLymphocytes 0.30 0.20-0.40\nMonocytes 0.05\nEosinophils 0.03 1-4')
        self.assertEqual(set(rows), {'Neutrophils', 'Lymphocytes'})
        self.assertEqual({h['name'] for h in held}, {'Monocytes', 'Eosinophils'})

    def test_existing_layouts_still_read(self):
        self.assertEqual(values('TEST RESULT UNIT REFERENCE RANGE\nHemoglobin 135 g/L 120-160\nPlatelet count 250 x10^9/L 150-400'),
                         {'Hemoglobin (Hgb)': 135.0, 'Platelets (PLT)': 250.0})
        self.assertEqual(values('TEST REFERENCE RANGE RESULT\nCreatinine mg/dL 0.6-1.2 1.4'), {'Serum Creatinine': 1.4})


class UrinalysisTests(unittest.TestCase):
    def test_urinalysis_rows_are_read_under_the_heading(self):
        found = values(URINALYSIS)
        self.assertEqual(found['Urine Color'], 'light yellow')
        self.assertEqual(found['Urine Transparency'], 'slightly turbid')
        self.assertEqual(found['Urine pH'], 6.0)
        self.assertEqual(found['Urine Specific Gravity'], 1.015)
        self.assertEqual(found['Urine Protein'], 'trace')
        self.assertEqual(found['Urine Glucose'], 'negative')
        self.assertEqual(found['Urine Pus Cells'], '10-15')
        self.assertEqual(found['Urine RBC'], '0-2')
        self.assertEqual(found['Urine Bacteria'], 'moderate')
        # Urine RBC and glucose are never filed as blood results.
        self.assertNotIn('Red Blood Cell (RBC)', found)
        self.assertNotIn('Glucose', found)

    def test_microscopy_without_heading_is_held(self):
        parsed = parse('Pus cells: 2-5 /hpf\nRBC: 0-2 /hpf')
        self.assertEqual(parsed['biomarkers'], [])
        self.assertEqual(len(parsed['unresolvedLines']), 2)

    def test_blood_test_under_urine_heading_is_held(self):
        parsed = parse('URINALYSIS\nColor: Yellow\nHemoglobin 13.5 g/dL 12-16')
        self.assertNotIn('Hemoglobin (Hgb)', [b['name'] for b in parsed['biomarkers']])
        self.assertTrue(any('urine heading' in u['reason'] for u in parsed['unresolvedLines']))

    def test_new_heading_ends_the_urine_section(self):
        found = values('URINALYSIS\nGlucose: Negative\nCLINICAL CHEMISTRY\nGlucose 99 mg/dL 70-100')
        self.assertEqual(found, {'Urine Glucose': 'negative', 'Glucose': 99.0})

    def test_impossible_urine_values_are_held(self):
        rows, held = accepted('URINALYSIS\npH: 12.0\nColor: Yelow')
        self.assertEqual(rows, {})
        self.assertEqual(len(held) + len(parse('URINALYSIS\npH: 12.0\nColor: Yelow')['unresolvedLines']), 2)

    def test_reference_first_header_swaps_columns(self):
        found = values('URINALYSIS\nTEST REFERENCE RANGE RESULT\nPus cells 0-5 10-15')
        self.assertEqual(found['Urine Pus Cells'], '10-15')


class FecalysisTests(unittest.TestCase):
    def test_fecalysis(self):
        found = values('ROUTINE FECALYSIS\nColor: Brown\nConsistency: Soft\nPus cells: 0-2 /hpf\nOva/Parasites: No ova or parasite seen')
        self.assertEqual(found, {'Stool Color': 'brown', 'Stool Consistency': 'soft', 'Stool Pus Cells': '0-2', 'Stool Ova/Parasites': 'none seen'})

    def test_parasite_found_goes_to_the_doctor(self):
        rows, held = accepted('FECALYSIS\nOva/Parasites: Ascaris lumbricoides ova')
        self.assertEqual(rows, {})
        self.assertEqual(held[0]['name'], 'Stool Ova/Parasites')


class SerologyTests(unittest.TestCase):
    def test_serology_and_blood_typing(self):
        found = values('Dengue NS1 Antigen: Positive\nHBsAg: Non-Reactive\nAnti-HCV: Nonreactive\nWidal Test O 1:160\n'
                       'Pregnancy test: Negative\nBlood Type: O Rh Positive')
        self.assertEqual(found, {'Dengue NS1 Antigen': 'positive', 'HBsAg': 'non-reactive', 'Anti-HCV': 'non-reactive',
                                 'Widal Typhi O': '1:160', 'Pregnancy Test (hCG)': 'negative', 'Blood Type (ABO)': 'O',
                                 'Rh Type': 'positive'})
        self.assertEqual(values('Blood type: AB+'), {'Blood Type (ABO)': 'AB positive'})

    def test_dengue_duo_heading_names_bare_igm_igg(self):
        found = values('DENGUE DUO\nNS1 Ag: Negative\nIgM: Positive\nIgG: Negative')
        self.assertEqual(found, {'Dengue NS1 Antigen': 'negative', 'Dengue IgM': 'positive', 'Dengue IgG': 'negative'})
        self.assertEqual(values('TYPHIDOT\nIgM: Positive'), {'Typhoid IgM': 'positive'})

    def test_hiv_is_always_reviewed(self):
        rows, held = accepted('HIV 1/2 Screening: Non-Reactive')
        self.assertEqual(rows, {})
        self.assertIn('always reviewed', held[0]['reason'])

    def test_unclear_wording_is_held(self):
        rows, held = accepted('Dengue IgM: Equivocal\nHBsAg: Reactive repeat test')
        self.assertEqual(rows, {})
        self.assertEqual(len(held), 2)


class LayoutTests(unittest.TestCase):
    def test_conventional_and_si_columns_must_agree(self):
        rows, _ = accepted('Glucose 99 mg/dL 70-100 5.5 mmol/L 3.9-5.5')
        self.assertEqual((rows['Glucose']['value'], rows['Glucose']['unit']), (99.0, 'mg/dL'))
        rows, held = accepted('Glucose 99 mg/dL 70-100 7.5 mmol/L 3.9-5.5')
        self.assertEqual(rows, {})
        self.assertEqual(values('Creatinine 1.0 mg/dL 0.6-1.2 88 umol/L 53-106'), {'Serum Creatinine': 1.0})

    def test_latest_dated_column_is_used(self):
        self.assertEqual(values('TEST 11/01/26 11/15/26 REFERENCE RANGE\nCreatinine 1.1 1.3 mg/dL 0.6-1.2'), {'Serum Creatinine': 1.3})
        self.assertEqual(values('TEST 2026-11-15 2026-11-01 UNIT REFERENCE\nPotassium 4.9 4.1 mmol/L 3.5-5.1'), {'Potassium (K+)': 4.9})
        self.assertEqual(values('TEST CURRENT PREVIOUS UNIT REFERENCE\nSodium 138 141 mmol/L 135-145'), {'Sodium (Na+)': 138.0})

    def test_unclear_dated_columns_are_held(self):
        # 03/04 and 04/03: which is later depends on the date format.
        parsed = parse('TEST 03/04/26 04/03/26 REFERENCE RANGE\nCreatinine 1.1 1.3 mg/dL 0.6-1.2')
        self.assertEqual(parsed['biomarkers'], [])
        # A missing previous value leaves the column unclear.
        parsed = parse('TEST 11/01/26 11/15/26 REFERENCE RANGE\nCreatinine 1.3 mg/dL 0.6-1.2')
        self.assertEqual(parsed['biomarkers'], [])

    def test_collection_dates_are_not_result_columns(self):
        self.assertEqual(values('Date collected: 11/15/26  Date released: 11/16/26\nHemoglobin 135 g/L 120-160'), {'Hemoglobin (Hgb)': 135.0})


class AgreementTests(unittest.TestCase):
    def test_two_engines_must_agree_on_text_results(self):
        one = parse('URINALYSIS\nColor: Yellow\nProtein: Negative')
        two = parse('URINALYSIS\nColor: Amber\nProtein: Negative')
        rows, held = accept_readings([one, two], ['tesseract', 'rapidocr'])
        self.assertEqual([r['name'] for r in rows], ['Urine Protein'])
        self.assertEqual(held[0]['reason'], 'The readings disagree on the value.')


class FindingTests(unittest.TestCase):
    def lab(self, *rows):
        return [{'id': 'L1', 'state': 'verified', 'biomarkers': [dict(zip(('name', 'value', 'unit'), row)) for row in rows]}]

    def test_results_become_diagnostic_evidence(self):
        concepts = {f['concept'] for f in lab_findings(self.lab(('Urine Pus Cells', '10-15', '/hpf'), ('Urine RBC', '5-10', '/hpf'),
                                                                ('Dengue NS1 Antigen', 'positive', None), ('Typhoid IgM', 'positive', None)))}
        self.assertEqual(concepts, {'pyuria', 'blood in urine', 'dengue test positive', 'typhoid test positive'})

    def test_normal_results_are_not_evidence(self):
        self.assertEqual(lab_findings(self.lab(('Urine Pus Cells', '0-2', '/hpf'), ('Urine RBC', '0-2', '/hpf'),
                                               ('Dengue NS1 Antigen', 'negative', None), ('Dengue IgG', 'positive', None))), [])



class FlagFirstAndDropoutTests(unittest.TestCase):
    """Report from a hospital that prints the H/L flag before the result; Tesseract drops decimal points."""

    def test_flag_printed_before_the_result(self):
        rows, _ = accepted('TEST RESULT UNIT REFERENCE RANGE\nSegmented Neutrophil H 66 % 45 - 65\nHemoglobin L 9.8 g/dL 14.0 - 17.0\n'
                           'WBC Count 6.78 X10^9/L 4.5 - 11.0\nRBC Count 4.0 X10^12/L 3.8 - 5.2')
        self.assertEqual({n: (r['value'], r['status']) for n, r in rows.items()},
                         {'Neutrophils': (66.0, 'high'), 'Hemoglobin (Hgb)': (9.8, 'low'),
                          'White Blood Cell (WBC)': (6.78, 'uninterpreted'), 'Red Blood Cell (RBC)': (4.0, 'uninterpreted')})

    def readings(self, *texts):
        return [parse(t) for t in texts]

    def test_lost_decimal_point_is_set_aside_when_impossible(self):
        rapid = 'Hemoglobin 9.8 g/dL 14.0 - 17.0'
        rows, held = accept_readings(self.readings(rapid, 'Hemoglobin 98 g/dL 14.0 - 17.0', 'Hemoglobin 9.8 g/dL 14.0 - 17.0'),
                                     ['rapidocr', 'tesseract', 'tesseract'])
        self.assertEqual([(r['name'], r['value']) for r in rows], [('Hemoglobin (Hgb)', 9.8)])

    def test_two_engines_must_still_agree(self):
        # Only RapidOCR read 9.8; Tesseract read 98 twice. No two-engine agreement: held.
        rows, held = accept_readings(self.readings('Hemoglobin 9.8 g/dL 14.0 - 17.0', 'Hemoglobin 98 g/dL 14.0 - 17.0',
                                                   'Hemoglobin 98 g/dL 14.0 - 17.0'), ['rapidocr', 'tesseract', 'tesseract'])
        self.assertEqual(rows, [])

    def test_plausible_alternative_keeps_the_row_held(self):
        # 0.5 and 5 both fit a 0-6 range: the decimal point cannot be settled from the range.
        rows, _ = accept_readings(self.readings('Eosinophils 5 % 0-6', 'Eosinophils 0.5 % 0-6', 'Eosinophils 5 % 0-6'),
                                  ['rapidocr', 'tesseract', 'tesseract'])
        self.assertEqual(rows, [])

    def test_different_digits_are_never_set_aside(self):
        rows, _ = accept_readings(self.readings('Hemoglobin 9.8 g/dL 14.0 - 17.0', 'Hemoglobin 9.8 g/dL 14.0 - 17.0',
                                                'Hemoglobin 96 g/dL 14.0 - 17.0'), ['rapidocr', 'tesseract', 'tesseract'])
        self.assertEqual(rows, [])

    def test_one_engine_cannot_outvote_the_other(self):
        # Three Tesseract readings of a wrong range against RapidOCR: the range is settled by the value, not by votes.
        rows, _ = accept_readings(self.readings('WBC 6.78 x10^9/L 4.5 - 11.0', 'WBC 6.78 x10^9/L 45-110',
                                                'WBC 6.78 x10^9/L 45-110', 'WBC 6.78 x10^9/L 45-110'),
                                  ['rapidocr', 'tesseract', 'tesseract', 'tesseract'])
        self.assertEqual(rows[0]['referenceRange'], '4.5 - 11.0')
        rows, held = accept_readings(self.readings('Sodium 140 mmol/L 135-145', 'Sodium 140 mmol/L 136-146',
                                                   'Sodium 140 mmol/L 136-146'), ['rapidocr', 'tesseract', 'tesseract'])
        self.assertEqual(rows, [])
        self.assertIn('reference range', held[0]['reason'])


    def test_garbled_name_fragment_before_the_value(self):
        self.assertEqual(values('RDW-.CV 15.4 % 11.0-16.0'), {'Red Cell Distribution Width (RDW)': 15.4})
        # A flag letter is never treated as part of the name.
        self.assertEqual(accepted('Hemoglobin L 9.8 g/dL 14-17')[0]['Hemoglobin (Hgb)']['status'], 'low')


if __name__ == '__main__':
    unittest.main()

"""Lab request helpers: sections, merged preparation, reference ranges and high/low flags."""
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from services.lab_request_pdf import (flag_for, grouped, impression_text, lab_section, parse_range,
                                      preparation_notes, request_number)


class LabRequestLayoutTests(unittest.TestCase):
    def test_tests_are_grouped_by_laboratory_section_in_a_fixed_order(self):
        self.assertEqual(lab_section('Complete Blood Count'), 'Hematology')
        self.assertEqual(lab_section('FBS'), 'Clinical chemistry')
        self.assertEqual(lab_section('Urinalysis'), 'Clinical microscopy')
        self.assertEqual(lab_section('Dengue NS1 antigen'), 'Serology and immunology')
        self.assertEqual(lab_section('Sputum AFB smear'), 'Microbiology')
        self.assertEqual(lab_section('Chest X-ray PA'), 'Imaging and other tests')
        self.assertEqual(lab_section('Synthetic panel'), 'Other tests')
        rows = [{'details': 'Urinalysis'}, {'details': 'Synthetic panel'}, {'details': 'CBC'}, {'details': 'Lipid profile'}]
        self.assertEqual([section for section, _ in grouped(rows)],
                         ['Hematology', 'Clinical chemistry', 'Clinical microscopy', 'Other tests'])

    def test_fasting_tests_share_one_instruction_using_the_longest_fast(self):
        notes = preparation_notes(['FBS', 'Lipid profile', 'Urinalysis', 'CBC'])
        self.assertEqual(notes[0], 'Fast 10 to 12 hours before the blood test (for: FBS, Lipid profile).')
        self.assertIn('Urinalysis', notes[1])
        self.assertEqual(len(notes), 2)
        self.assertIn('takes about 2 hours', ' '.join(preparation_notes(['OGTT'])))
        self.assertEqual(preparation_notes(['CBC']), [])

    def test_printed_ranges_are_read_in_common_formats(self):
        self.assertEqual(parse_range('12.0-16.0'), (12.0, 16.0))
        self.assertEqual(parse_range('150 – 400'), (150.0, 400.0))
        self.assertEqual(parse_range('4.0 to 11.0 x10^9/L'), (4.0, 11.0))
        self.assertEqual(parse_range('<200'), (None, 200.0))
        self.assertEqual(parse_range('> 40'), (40.0, None))
        self.assertIsNone(parse_range('Negative'))
        self.assertIsNone(parse_range(''))

    def test_flags_use_the_lab_range_first_and_the_standard_range_only_when_none_was_printed(self):
        self.assertEqual(flag_for('Fasting blood sugar', 5, None, unit='mmol/L'), ('', ''))
        for reference, expected in [('<40','H'), ('<=40',''), ('>40','L'), ('>=40',''), ('Male >40 / Female >50','')]:
            self.assertEqual(flag_for('Marker', 40, reference), (expected, reference))
        self.assertEqual(flag_for('Platelet count', 95, '150-400'), ('L', '150-400'))
        self.assertEqual(flag_for('Total cholesterol', 236, '<200'), ('H', '<200'))
        self.assertEqual(flag_for('Hemoglobin', '13.2', '12.0-16.0'), ('', '12.0-16.0'))
        self.assertEqual(flag_for('Fasting blood sugar', 132, None, unit='mg/dL'), ('H', '70-99 (standard)'))
        self.assertEqual(flag_for('Glucose, urine', 'Negative', 'Negative'), ('', 'Negative'))
        self.assertEqual(flag_for('Synthetic marker', 5, ''), ('', ''))

    def test_no_flag_when_the_report_prints_separate_ranges_for_men_and_women(self):
        self.assertEqual(flag_for('Hemoglobin', 12.5, 'M: 13.0-17.0 / F: 12.0-15.0'), ('', 'M: 13.0-17.0 / F: 12.0-15.0'))

    def test_a_high_hdl_is_not_flagged_and_hdl_is_not_read_as_total_cholesterol(self):
        self.assertEqual(flag_for('HDL cholesterol', 72, None, unit='mg/dL'), ('', '40 or more (standard)'))
        self.assertEqual(flag_for('HDL cholesterol', 32, None, unit='mg/dL')[0], 'L')

    def test_impression_and_request_number(self):
        self.assertEqual(impression_text('Dengue fever [ICD-10: A90]; Hypertension [ICD-10: I10]'),
                         'Dengue fever (ICD-10 A90); Hypertension (ICD-10 I10)')
        first = request_number({'consultationId': 'visit-1'})
        self.assertRegex(first, r'^LR-[0-9A-F]{8}$')
        self.assertEqual(first, request_number({'consultationId': 'visit-1', 'id': 'other'}))
        self.assertNotEqual(first, request_number({'consultationId': 'visit-2'}))


if __name__ == '__main__':
    unittest.main()

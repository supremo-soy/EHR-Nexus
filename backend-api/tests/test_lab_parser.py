"""Synthetic source-linked laboratory parser and gateway checks."""
import unittest
import io
from werkzeug.datastructures import FileStorage
from unittest.mock import patch
from clinical_core.ocr import parse_and_extract_lab_document as parse
import test_phase1_access as fixtures


class LabParserTests(unittest.TestCase):
    def test_hospital_reference_first_cumulative_table(self):
        result=parse('TEST NAME\tUNIT\tREFERENCE RANGE\t11-29-25\n'
            'Red Blood Cell\tx 10^12/L\t4.50 - 5.90\t4.8\n'
            'Hemoglobin\tg/L\t140 - 165\t150\n'
            'Hematocrit\t0.415 - 0.490\t0.45\n'
            'MCV\tfL\t80 - 96\t88\n'
            'Neutrophils\t40 - 70\t60\n'
            'Promyelocyte\t0 - 0\t0\n'
            'Myelocytes\t0 - 0\t0\n'
            'Metamyelocytes\t0 - 0\t0\n'
            'Stabs\t0 - 6\t2\n'
            'Blasts\t0 - 0\t0\n'
            'Atypical Mononuclear Cell\t0 - 0\t0\n'
            'Creatinine (Blood)\tumol/L\t64 - 104\t86\n'
            'eGFR\tmL/min\t>60\t85\n'
            'ALT (SGPT)\tU/L\t5 - 55\t25\n'
            'PT INR\tLess than 1.4\t1.0')
        self.assertEqual(result['detectedCount'],15)
        self.assertEqual(result['unresolvedLines'],[])
        self.assertEqual([r['value'] for r in result['biomarkers']], [4.8,150,.45,88,60,0,0,0,2,0,0,86,85,25,1])
        self.assertIsNone(result['biomarkers'][4]['unit'])
        self.assertEqual(result['biomarkers'][-1]['referenceRange'],'Less than 1.4')

    def test_unreadable_reference_does_not_extract_unit_exponent(self):
        result=parse('TEST NAME UNIT REFERENCE RANGE RESULT\nRBC x 10^12/L unclear 4.8')
        self.assertEqual(result['detectedCount'],0)
        self.assertEqual(len(result['unresolvedLines']),1)

    def test_control_row_with_no_reference_keeps_explicit_result_and_unit(self):
        row=parse('TEST NAME UNIT REFERENCE RANGE RESULT\nPT Control Second(s) 11.5')['biomarkers'][0]
        self.assertEqual(row['value'],11.5)
        self.assertEqual(row['unit'],'Second(s)')
        self.assertIsNone(row['referenceRange'])
    def test_cbc_table_observations_units_and_ranges(self):
        rows=parse('WBC\t8.2\t10^9/L\t4.0–11.0\nRBC 4.5 10^6/uL 4.0-5.5\nHct 40 % 36-48\nMCV 88 fL 80-100\nMCHC 33 g/dL 32-36')['biomarkers']
        self.assertEqual(len(rows),5)
        self.assertEqual(rows[0]['unit'],'10^9/L')
        self.assertEqual(rows[0]['referenceRange'],'4.0–11.0')
        self.assertEqual(rows[4]['name'],'Mean Corpuscular Hemoglobin Concentration (MCHC)')
        self.assertTrue(all(row['status']=='uninterpreted' for row in rows))

    def test_alias_annotations_unit_first_and_page_source(self):
        rows=parse('--- Page 2 ---\nHemoglobin (Hgb): 13.5 g/dL\nSodium (Na+) 140 mmol/L\nMCV (fL) 88\nHct % 40')['biomarkers']
        self.assertEqual(len(rows),4)
        self.assertEqual(rows[0]['sourcePage'],2)
        self.assertEqual(rows[0]['sourceLine'],2)
        self.assertEqual([r['unit'] for r in rows],['g/dL','mmol/L','fL','%'])

    def test_multiple_columns_do_not_merge_distinct_or_repeated_results(self):
        result=parse('WBC 8 K/uL   Hgb 13 g/dL\nWBC 9 K/uL')
        self.assertEqual([r['value'] for r in result['biomarkers']],[8,13,9])
        self.assertIn('Repeated analyte',result['biomarkers'][0]['reviewIssues'][-1])

    def test_source_flags_only_no_fasting_inference_or_default_bounds(self):
        rows=parse('Glucose 500\nGlucose 110 mg/dL 70-100 H\nFasting Glucose 95 mg/dL\nCRP 3 mg/L (High)')['biomarkers']
        self.assertEqual(rows[0]['name'],'Glucose')
        self.assertEqual(rows[0]['status'],'uninterpreted')
        self.assertIsNone(rows[0]['unit']);self.assertIsNone(rows[0]['referenceRange'])
        self.assertEqual(rows[1]['status'],'high')
        self.assertEqual(rows[2]['name'],'Fasting Blood Glucose')
        self.assertEqual(rows[3]['status'],'high')

    def test_inequalities_qualitative_and_ambiguous_numbers_preserved(self):
        rows=parse('Troponin I <0.01 ng/mL ref <0.04\nGlucose 5,8 mmol/L\nCRP negative')['biomarkers']
        self.assertEqual(rows[0]['value'],'<0.01')
        self.assertEqual(rows[0]['referenceRange'],'<0.04')
        self.assertEqual(rows[1]['value'],'5,8')
        self.assertIn('Comma-formatted',rows[1]['reviewIssues'][0])
        self.assertEqual(rows[2]['value'],'negative')

    def test_printed_comparators_and_scientific_count_units_are_preserved(self):
        result = parse('Troponin I ≤ 0.01 ng/mL ref ≤ 0.04\n'
                       'RBC 4.81 × 10¹²/L 4.50−5.90\n'
                       'WBC 7.2 × 10⁹ / L 4.0–11.0')
        self.assertEqual(result['unresolvedLines'], [])
        self.assertEqual(
            [(row['value'], row['unit'], row['referenceRange']) for row in result['biomarkers']],
            [('≤ 0.01', 'ng/mL', '≤ 0.04'), (4.81, '× 10¹²/L', '4.50−5.90'),
             (7.2, '× 10⁹ / L', '4.0–11.0')],
        )
        self.assertTrue(all(not row['reviewIssues'] for row in result['biomarkers']))

    def test_additional_numeric_cells_never_become_a_single_result(self):
        result = parse('TEST NAME RESULT UNIT REFERENCE RANGE\n'
                       'Glucose 95 mg/dL 70-100 96\n'
                       'WBC 1 234 K/uL 4-11\n'
                       'Hemoglobin 150 g/L 140-165 | H | 155\n'
                       'MCV 88 fL 80-100')
        self.assertEqual([row['value'] for row in result['biomarkers']], [88])
        self.assertEqual([row['line'] for row in result['unresolvedLines']], [2, 3, 4])

    def test_unknown_unit_requires_review_and_preserves_only_labeled_range(self):
        rows = parse('WBC 8.2 turtles ref 4-11\nHemoglobin 150 unsupported 140-165\n'
                     'MCV 88 fL reference interval: 80-100')['biomarkers']
        self.assertEqual([row['value'] for row in rows], [8.2, 150, 88])
        self.assertEqual([row['unit'] for row in rows], [None, None, 'fL'])
        self.assertEqual([row['referenceRange'] for row in rows], ['4-11', None, '80-100'])
        self.assertTrue(all('Unit not recognized' in row['reviewIssues'][0] for row in rows[:2]))

    def test_unreadable_reference_only_and_headers_do_not_become_results(self):
        result=parse('Glucose ref 70-100\nWBC 4-11\nPatient 123\nMCHC Result Unit Range\nLe Fs [=]')
        self.assertEqual(result['detectedCount'],0)
        self.assertTrue(result['warnings'])
        self.assertEqual(len(result['unresolvedLines']),3)

    def test_simple_wrapped_row_and_csv(self):
        rows=parse('WBC\n8.2 K/uL ref 4-11\nHgb,13.5,g/dL,12-17.5\n"Platelets","280","K/uL","150-450"')['biomarkers']
        self.assertEqual(len(rows),3)
        self.assertIn('\n',rows[0]['sourceText'])
        self.assertEqual(rows[1]['referenceRange'],'12-17.5')
        self.assertEqual(rows[2]['value'],280)
        self.assertTrue(rows[2]['sourceText'].startswith('"Platelets"'))

    def test_size_bound(self):
        with self.assertRaises(ValueError):parse('a'*200001)

    def test_reference_before_result_table_and_unclear_unit(self):
        rows=parse('TEST NAME UNIT REFERENCE RANGE RESULT\nRed Blood Cell x 10^12/L 4.50-5.90 4.12\nHemoglobin aL 140-165 152\neGFR mL/min >60 82')['biomarkers']
        self.assertEqual([row['value'] for row in rows],[4.12,152,82])
        self.assertEqual(rows[0]['unit'],'x 10^12/L')
        self.assertEqual(rows[0]['referenceRange'],'4.50-5.90')
        self.assertIsNone(rows[1]['unit'])
        self.assertTrue(any('unclear' in issue for issue in rows[1]['reviewIssues']))
        self.assertEqual(rows[2]['referenceRange'],'>60')

    def test_multiple_dated_columns_and_missing_results_are_unresolved(self):
        result=parse('TEST NAME UNIT REFERENCE RANGE RESULT\nHemoglobin g/L 140-165 152 150\nALT U/L 5-55')
        self.assertEqual(result['detectedCount'],0)
        self.assertEqual(len(result['unresolvedLines']),2)

    def test_result_before_reference_does_not_flip_columns(self):
        rows=parse('TEST NAME RESULT UNIT REFERENCE RANGE\nHemoglobin 152 g/L 140-165')['biomarkers']
        self.assertEqual(rows[0]['value'],152)
        self.assertEqual(rows[0]['referenceRange'],'140-165')

    def test_jfif_uses_jpeg_signature_validation(self):
        from routes.upload import allowed_file, validate_file_content
        self.assertTrue(allowed_file('sample.jfif'))
        self.assertTrue(validate_file_content(FileStorage(stream=io.BytesIO(b'\xff\xd8\xfftest')),'jfif'))
        self.assertFalse(validate_file_content(FileStorage(stream=io.BytesIO(b'fake')),'jfif'))

    def test_additional_image_upload_formats_check_signatures(self):
        from routes.upload import validate_file_content
        for ext,content in [('webp',b'RIFF0000WEBPxxxx'),('bmp',b'BM0000')]:
            self.assertTrue(validate_file_content(FileStorage(stream=io.BytesIO(content)),ext))
            self.assertFalse(validate_file_content(FileStorage(stream=io.BytesIO(b'fake image')),ext))


class ParserGatewayTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.Phase1AccessTests();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)

    def test_role_validation_and_local_versioned_fallback(self):
        self.assertEqual(self.fixture.call('patient-a','post','/upload/extract-labs',json={'text':'WBC 8 K/uL'}).status_code,403)
        for value in ([], {'text':55}, {'text':'a'*200001}):
            self.assertEqual(self.fixture.call('doctor-a','post','/upload/extract-labs',json=value).status_code,400)
        with patch('services.ai.ai_client._post_json',return_value={'status':'success','contractVersion':3,'parserVersion':'2.1.0','biomarkers':[]}):
            response=self.fixture.call('doctor-a','post','/upload/extract-labs',json={'text':'WBC 8 K/uL'})
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(response.json['extracted']['parserVersion'],'3.0.1')
        self.assertEqual(response.json['extracted']['detectedCount'],1)


if __name__=='__main__':unittest.main()

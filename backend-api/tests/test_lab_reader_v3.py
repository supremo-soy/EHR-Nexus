"""Lab reader 3: Philippine test names, look-alike letters, units, page geometry and extra readings."""
import unittest
from unittest.mock import patch
from clinical_core.ocr import (parse_and_extract_lab_document as parse, accept_readings, accept_single_reading, canonical_lab_name,
                               canonical_unit, unit_key, is_known_unit, ALIASES, SECTION_ALIASES, _GLYPHS)
from clinical_core.lab_specimens import alias_key


def rows(text):
    return {row['name']: row for row in parse(text)['biomarkers']}


class PrintedNameTests(unittest.TestCase):
    def test_every_printed_name_means_one_test(self):
        meanings = {}
        for alias, name in ALIASES:
            meanings.setdefault(alias_key(alias), set()).add(name)
        self.assertEqual({key: names for key, names in meanings.items() if len(names) > 1}, {})
        self.assertEqual({key: names for key, names in _GLYPHS.items() if len(names) > 1}, {})

    def test_names_philippine_laboratories_print(self):
        for printed, name in {'FBS': 'Fasting Blood Glucose', 'RBS': 'Glucose', 'Segmenters': 'Neutrophils', 'SGPT': 'Alanine Aminotransferase (ALT)',
                              'Blood Uric Acid': 'Uric Acid', 'BloodUricAcid': 'Uric Acid', 'HDL-Cholesterol': 'High-Density Lipoprotein (HDL)',
                              'Hemoglobin Mass Concentration': 'Hemoglobin (Hgb)', 'Total Bilirubin': 'Total Bilirubin', 'Protime': 'Prothrombin Time (PT)',
                              'CA 19-9': 'CA 19-9', 'FT4': 'Free T4 (FT4)', 'Alk. Phosphatase': None, 'ESR': 'Erythrocyte Sedimentation Rate (ESR)'}.items():
            with self.subTest(printed=printed):
                self.assertEqual(canonical_lab_name(printed), name)

    def test_a_longer_name_is_never_read_as_the_shorter_one_inside_it(self):
        self.assertEqual(list(rows('Non-HDL Cholesterol 3.2 mmol/L 0-3.8')), ['Non-HDL Cholesterol'])
        self.assertEqual(list(rows('HDL-Cholesterol 1.2 mmol/L 0.9-1.6')), ['High-Density Lipoprotein (HDL)'])
        self.assertEqual(list(rows('Urine Creatinine 9.1 mmol/L 3-18')), ['Urine Creatinine'])
        self.assertEqual(list(rows('Ionized Calcium 1.20 mmol/L 1.13-1.32')), ['Ionized Calcium'])
        self.assertEqual(list(rows('Troponin T 0.01 ng/mL 0-0.1')), ['Cardiac Troponin T'])
        self.assertEqual(list(rows('Absolute Neutrophil Count 4.2 x10^9/L 2.0-7.5')), ['Absolute Neutrophil Count'])

    def test_urine_results_are_not_entered_as_blood_tests(self):
        report = parse('Creatinine (urine) 9.1 mmol/L 3-18\nCreatinine, random urine 9.1 mmol/L')
        self.assertEqual(report['biomarkers'], [])
        self.assertTrue(all('urine' in row['reason'] for row in report['unresolvedLines']))
        for text in ('Albumin: Negative', 'Albumin +1'):
            self.assertEqual(parse(text)['biomarkers'], [], text)
        self.assertEqual(rows('URINALYSIS\nAlbumin +1')['Urine Protein']['value'], '1+')

    def test_one_test_under_two_names_is_one_result(self):
        report = parse('SGPT/ALT 35.0 U/L 0.0-41.0\nSGOT (AST) 20 U/L 0-38')
        self.assertEqual([(r['name'], r['value']) for r in report['biomarkers']], [('Alanine Aminotransferase (ALT)', 35), ('Aspartate Aminotransferase (AST)', 20)])
        self.assertEqual(report['unresolvedLines'], [])

    def test_look_alike_letters_in_long_names_only(self):
        self.assertEqual(set(rows('Tota1 Blllrubin 2.8 umol/L 3.4-20.5\nAlbumln 36.4 g/L 35.0-52.0\nBasophlls 1 % 0-1')), {'Total Bilirubin', 'Albumin', 'Basophils'})
        self.assertEqual(parse('A1T 35 U/L 0-41')['biomarkers'], [])

    def test_short_names_count_only_at_the_start_of_a_cell(self):
        self.assertEqual(parse('Continue Vitamin B1 100 mg daily')['biomarkers'], [])
        self.assertEqual(set(rows('Free T4 15 pmol/L 12-22 T3 2.0 nmol/L 1.3-3.1')), {'Free T4 (FT4)', 'Total T3'})


class PrintedResultTests(unittest.TestCase):
    def test_units_printed_after_the_range_or_running_into_it(self):
        row = rows('FBS 5.20 3.89-5.83 mmol/L')['Fasting Blood Glucose']
        self.assertEqual((row['value'], row['unit'], row['referenceRange']), (5.2, 'mmol/L', '3.89-5.83'))
        row = rows('WBC Count 9.4 x10^9/L4.5-11.0')['White Blood Cell (WBC)']
        self.assertEqual((row['value'], row['unit'], row['referenceRange']), (9.4, 'x10^9/L', '4.5-11.0'))

    def test_raised_exponents_read_in_odd_ways_are_one_unit(self):
        for text in ('x10^9/L', 'x10*9/L', 'x1079/L', "x10'9/L", 'x10⁹/L', 'X10^9/L', 'x10”9/L'):
            self.assertEqual(unit_key(text), 'x10^9/l', text)
            self.assertTrue(is_known_unit(text))
            self.assertEqual(canonical_unit(text), 'x10^9/L')
        self.assertNotEqual(unit_key('x10^9/L'), unit_key('x10^12/L'))

    def test_marks_flags_and_leaders_are_not_part_of_the_number(self):
        self.assertEqual(rows('Uric Acid *586 umol/L 150-420')['Uric Acid']['value'], 586)
        self.assertEqual(rows('Uric Acid 586* umol/L 150-420')['Uric Acid']['unit'], 'umol/L')
        self.assertEqual(rows('Hemoglobin ........ 140 g/L (120-160)')['Hemoglobin (Hgb)']['value'], 140)
        self.assertEqual(rows('Potassium 6.1 HH mmol/L 3.5-5.1')['Potassium (K+)']['status'], 'high')
        self.assertEqual(rows('Potassium 6.1 ↑ mmol/L 3.5-5.1')['Potassium (K+)']['status'], 'high')

    def test_unclear_numbers_are_not_guessed(self):
        self.assertEqual(parse('RDW-CV 13:1 % 11.5-14.5')['biomarkers'], [])
        self.assertEqual(parse('WBC O.82 K/uL 4-11')['biomarkers'], [])

    def test_a_ratio_needs_no_unit_and_zero_cells_is_ordinary(self):
        accepted, _ = accept_single_reading(parse('A/G Ratio 1.95 1.10-2.50\nINR 1.02 0.80-1.20\nEosinophils 0.00 0.01-0.04\nBasophils 0.02 0.00-0.01'))
        self.assertEqual({row['name'] for row in accepted}, {'Albumin/Globulin Ratio', 'INR', 'Eosinophils', 'Basophils'})
        _, held = accept_single_reading(parse('Lipase 0 U/L 13-60\nSodium -3 mmol/L 136-145\nBasophils 2 0-1'))
        self.assertEqual({row['name'] for row in held}, {'Lipase', 'Sodium (Na+)', 'Basophils'})

    def test_engines_must_still_agree_on_the_value(self):
        a, b = parse('WBC Count 9.4 x10^9/L 4.5-11.0'), parse('WBC Count 94 x10^9/L 4.5-11.0')
        accepted, held = accept_readings([a, b], ['tesseract', 'rapidocr'])
        self.assertEqual(accepted, [])
        self.assertEqual({option['value'] for option in held[0]['readings']}, {9.4, 94})

    def test_a_reference_range_needs_both_engines_too(self):
        a, b = parse('RDW-CV 12.7 % 11.5-14.95'), parse('RDW-CV 12.7 %')
        accepted, held = accept_readings([a, b], ['tesseract', 'rapidocr'])
        self.assertEqual(accepted, [])
        self.assertEqual(held[0]['reason'], 'Only one OCR engine read the reference range.')
        self.assertEqual(len(accept_readings([a, a], ['tesseract', 'rapidocr'])[0]), 1)

    def test_extra_wording_from_one_engine_does_not_block_a_clean_reading_of_the_other(self):
        a, b = parse('URINALYSIS\nPus Cells 2-4 /hpt'), parse('URINALYSIS\nPus Cells 2-4 /hpf')
        self.assertEqual([row['value'] for row in accept_readings([a, b], ['tesseract', 'rapidocr'])[0]], ['2-4'])
        self.assertEqual(accept_readings([a, a], ['tesseract', 'rapidocr'])[0], [])


class ResultsReachTheEngineTests(unittest.TestCase):
    """A printed line, read by the reader, as the finding the diagnosis engine receives."""
    def found(self, line):
        from clinical_core.measured_findings import lab_findings, lab_absences
        labs = [{'id': 'R', 'biomarkers': parse('--- Page 1 ---\n' + line)['biomarkers']}]
        return [f['concept'] for f in lab_findings(labs, 'female')], [f['concept'] for f in lab_absences(labs, 'female')]

    def test_ranges_with_one_limit(self):
        for line, concept in (('SGPT (ALT)\t180\tU/L\t<41', 'raised liver enzymes'), ('ALT\t180\tIU/L\tUp to 41', 'raised liver enzymes'),
                              ('SGOT\t90\tU/L\tless than 40', 'raised liver enzymes'), ('CRP\t88\tmg/L\t< 5', 'raised crp'),
                              ('Troponin I\t2.4\tng/mL\t<=0.04', 'raised troponin')):
            with self.subTest(line=line):
                self.assertEqual(self.found(line)[0], [concept])
                value = line.split('\t')[1]
                abnormal, normal = self.found(line.replace(f'\t{value}\t', '\t0.01\t'))
                self.assertEqual((abnormal, normal), ([], [concept]))

    def test_one_limit_says_nothing_about_the_other_side(self):
        self.assertEqual(self.found('TSH\t0.01\tuIU/mL\t<4.2'), ([], ['high tsh']))
        self.assertEqual(self.found('TSH\t9.0\tuIU/mL\t<4.2'), (['high tsh'], ['low tsh']))
        self.assertEqual(self.found('TSH\t0.1\tuIU/mL\t>0.4'), (['low tsh'], ['high tsh']))
        self.assertEqual(self.found('TSH\t2.0\tuIU/mL\t>0.4'), ([], ['low tsh']))

    def test_the_limit_itself(self):
        from clinical_core.measured_findings import _range_status
        for printed, value, status in (('<41', 41, 'high'), ('Up to 41', 41, 'not high'), ('≤ 41', 41.1, 'high'), ('>60', 60, 'low'), ('≥60', 60, 'not low'),
                                       ('150,000-400,000', 85000, 'low'), ('4.5 – 11', 12, 'high'), ('1,5-3,5', 9, None), ('see note', 9, None), ('', 9, None)):
            with self.subTest(printed=printed):
                self.assertEqual(_range_status({'referenceRange': printed}, value), status)
        self.assertEqual(_range_status({'referenceRange': '<41', 'status': 'normal'}, 90), 'normal')

    def test_whole_cell_counts(self):
        for line, concept in (('Platelets\t85,000\t/uL\t150,000-400,000', 'low platelets'), ('Platelet Count\t85000\t/µL\t150000-400000', 'low platelets'),
                              ('Platelet Count\t85,000\t150,000-400,000\t/uL', 'low platelets'), ('WBC\t17200\t/uL\t4500-11000', 'high white cell count'),
                              ('WBC\t2,100\tcells/cumm\t4,500-11,000', 'low white cell count'), ('WBC\t600\t/uL\t4500-11000', 'low white cell count')):
            with self.subTest(line=line):
                self.assertEqual(self.found(line)[0], [concept])
        self.assertEqual(self.found('Platelets\t250,000\t/uL\t150,000-400,000'), ([], ['low platelets']))
        self.assertEqual(accept_single_reading(parse('--- Page 1 ---\nPlatelets\t250,000\t/uL\t150,000-400,000'))[0][0]['value'], 250000)

    def test_a_count_unit_that_lost_its_thousands_is_held(self):
        for line in ('WBC\t8.2\t/uL\t4.5-11.0', 'Platelet Count\t250\t/uL\t150-400', 'Platelets\t85,000\tx10^9/L\t150-400', 'Platelets\t85,000\t/uL\t150-400'):
            with self.subTest(line=line):
                self.assertEqual(accept_single_reading(parse('--- Page 1 ---\n' + line))[0], [])
        self.assertEqual(self.found('Platelet Count\t250\t/uL\t150-400')[0], [])

    def test_urine_counts_never_take_the_blood_unit(self):
        for row in parse('--- Page 1 ---\nURINALYSIS\nRBC\t12\t/uL\t0-17')['biomarkers']:
            self.assertNotEqual(unit_key(row['unit']), '/ul')


class PrintedPatientTests(unittest.TestCase):
    def several(self, *pages, second=None):
        from clinical_core.document_identity import source_identity
        join = lambda lines: '\n'.join(f'--- Page {i + 1} ---\n{line}' for i, line in enumerate(lines))
        return source_identity(join(pages), join(second) if second else None)['multiplePatients']

    def test_the_rest_of_the_line_is_not_part_of_the_name(self):
        self.assertFalse(self.several('Patient Name: DELA CRUZ, JUAN\tAge/Sex: 49 / M', 'Patient Name: DELA CRUZ, JUAN Age/Sex: 4q / M'))
        self.assertFalse(self.several('Patient Name: JUAN S. DELA CRUZ', 'Patient Name: JUAN DELA CRUZ', 'Patient Name: DELA CRUZ, JUAN'))

    def test_look_alike_letters_are_one_patient_but_different_names_are_not(self):
        self.assertFalse(self.several('Patient Name: CARLO DIZON', 'Patlent Name: CAR1O DI20N'))
        for other in ('MARIO SANTOS', 'MARIA SANTOS JR', 'MARIA SANTOS CRUZ', 'ANA SANTOS'):
            self.assertTrue(self.several('Patient Name: MARIA SANTOS', f'Patient Name: {other}'), other)
        self.assertTrue(self.several('Patient ID: A-100', 'Patient ID: A-700'))

    def test_one_misread_letter_is_settled_by_the_other_engine(self):
        pages = ('Patient Name: JUAN CRUZ', 'Patient Name: JUAN CRUS')
        self.assertTrue(self.several(*pages))
        self.assertFalse(self.several(*pages, second=('Patient Name: JUAN CRUZ', 'Patient Name: JUAN CRUZ')))
        # The other engine must have read a label on every labeled page, and must itself see one patient.
        self.assertTrue(self.several(*pages, second=('Patient Name: JUAN CRUZ', 'no label here')))
        self.assertTrue(self.several('Patient Name: JUAN CRUZ', 'Patient Name: ANA REYES', second=('Patient Name: JUAN CRUZ', 'Patient Name: ANA REYE5')))
        self.assertTrue(self.several('Patient Name: JUAN CRUZ', 'unreadable', second=('unreadable', 'Patient Name: ANA REYES')))
        # A label only the second engine found still counts.
        self.assertTrue(self.several('Patient Name: JUAN CRUZ', 'unreadable', second=('Patient Name: JUAN CRUZ', 'Patient Name: ANA REYES')))


def sheet(shadow=False):
    """A white page with text-like marks on a dark desk, photographed slightly from the side."""
    import cv2
    import numpy as np
    page = np.full((1000, 720, 3), 235, 'uint8')
    for y in range(100, 900, 60):
        cv2.putText(page, 'Hemoglobin 140 g/L 120-160', (60, y), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (20, 20, 20), 2)
    if shadow:
        page[:, 360:] = (page[:, 360:] * .45).astype('uint8')
    corners = np.array([[140, 90], [820, 150], [790, 1120], [110, 1060]], 'float32')
    matrix = cv2.getPerspectiveTransform(np.array([[0, 0], [719, 0], [719, 999], [0, 999]], 'float32'), corners)
    desk = np.full((1250, 950, 3), 70, 'uint8')
    warped = cv2.warpPerspective(page, matrix, (950, 1250))
    inside = cv2.warpPerspective(np.full((1000, 720), 255, 'uint8'), matrix, (950, 1250))
    desk[inside > 0] = warped[inside > 0]
    from PIL import Image
    lines = []
    for y in range(100, 900, 60):
        box = cv2.perspectiveTransform(np.array([[[60, y - 22], [640, y - 22], [640, y + 6], [60, y + 6]]], 'float32'), matrix)[0]
        lines.append([(float(a), float(b)) for a, b in box])
    return Image.fromarray(desk), lines


class PageGeometryTests(unittest.TestCase):
    def test_a_photographed_sheet_is_cut_out_and_flattened(self):
        from services.document_imaging import flatten_page
        image, lines = sheet()
        flat, changed = flatten_page(image, lines)
        self.assertTrue(changed)
        self.assertAlmostEqual(flat.width / flat.height, 720 / 1000, delta=.06)

    def test_nothing_is_cut_when_text_lies_outside_the_found_sheet(self):
        from services.document_imaging import flatten_page
        image, lines = sheet()
        self.assertEqual(flatten_page(image, lines + [[(10, 10), (90, 10), (90, 30), (10, 30)]]), (image, False))
        self.assertEqual(flatten_page(image, []), (image, False))
        # Half the page in shadow: the bright half alone must not be taken for the whole sheet.
        image, lines = sheet(shadow=True)
        result, changed = flatten_page(image, lines)
        if changed:
            self.assertAlmostEqual(result.width / result.height, 720 / 1000, delta=.08)

    def test_page_turn_follows_the_direction_that_reads_better(self):
        from PIL import Image
        from services.document_imaging import page_turn
        wide = [[(100, y), (700, y), (700, y + 30), (100, y + 30)] for y in range(100, 900, 80)]
        tall = [[(x, 100), (x + 30, 100), (x + 30, 700), (x, 700)] for x in range(100, 900, 80)]
        with Image.new('RGB', (1000, 1000), 'white') as image:
            def reader(good):
                angles = []
                def recognize(line):
                    angles.append(line.size)
                    return ('Hemoglobin', .95) if (len(angles) - 1) % 2 == good else ('zxqvk', .55)
                return recognize
            self.assertEqual(page_turn(image, wide, reader(0)), 0)
            self.assertEqual(page_turn(image, wide, reader(1)), 180)
            self.assertEqual(page_turn(image, tall, reader(0)), 90)
            self.assertEqual(page_turn(image, tall, reader(1)), 270)
            # Not enough lines, or nothing readable: the page stays as it is.
            self.assertEqual(page_turn(image, wide[:2], reader(1)), 0)
            self.assertEqual(page_turn(image, wide, lambda line: ('', 0.0)), 0)

    def test_geometry_failure_leaves_the_page_unchanged(self):
        from PIL import Image
        import services.document_processing as reader
        with Image.new('RGB', (400, 500), 'white') as image, patch.object(reader, 'second_engine', side_effect=RuntimeError('unavailable')), self.assertLogs('operations', 'WARNING'):
            self.assertEqual(reader.upright_page(image), (image, {}))

    def test_every_call_names_all_engine_switches(self):
        # RapidOCR keeps the switches of its last call; leaving one out would silently turn detection off.
        from PIL import Image
        import services.document_processing as reader
        calls = []
        class Engine:
            def __call__(self, pixels, **switches):
                calls.append(switches)
                return type('Result', (), {'boxes': None, 'txts': (), 'scores': ()})()
        with Image.new('RGB', (60, 60), 'white') as image, patch.object(reader, '_SECOND_ENGINE', Engine()):
            reader.find_lines(image); reader.read_line(image); reader.second_reading(image)
        self.assertTrue(all(set(call) == {'use_det', 'use_cls', 'use_rec'} for call in calls))
        self.assertEqual(calls[-1], {'use_det': True, 'use_cls': True, 'use_rec': True})


class ExtraReadingTests(unittest.TestCase):
    def read(self, texts, second):
        from PIL import Image
        import services.document_processing as reader
        given = iter(texts)
        used = []
        def ocr(image, timeout=60, layout=None):
            text = next(given)
            used.append(layout)
            return text, {'engineIdentity': {'implementation': 'native-tesseract'}, 'quality': 'review-required', 'confidence': 90}
        with Image.new('RGB', (800, 900), 'white') as image, patch.object(reader, 'ocr_image', side_effect=ocr), \
                patch.object(reader, 'second_reading', return_value=(second, {'engineIdentity': {'implementation': 'rapidocr'}})):
            _, _, _, agreement, _ = reader.read_both_engines(image, 1, 0)
        return agreement, used

    def test_agreement_needs_no_extra_reading(self):
        text = 'Hemoglobin 140 g/L 120-160'
        (accepted, held), used = self.read([text], text)
        self.assertEqual((len(accepted), held, len(used)), (1, [], 1))

    def test_extra_readings_stop_as_soon_as_nothing_is_left_to_settle(self):
        second = 'Hemoglobin 140 g/L 120-160\nWBC Count 9.4 x10^9/L 4.5-11.0'
        (accepted, held), used = self.read(['Hemoglobin 140 g/L 120-160', second], second)
        self.assertEqual({row['value'] for row in accepted}, {140, 9.4})
        self.assertEqual((held, len(used)), ([], 2))

    def test_a_different_value_stays_held_back_and_confirmed_rows_stay_confirmed(self):
        second = 'Hemoglobin 140 g/L 120-160\nPotassium 4.1 mmol/L 3.5-5.1'
        first = 'Hemoglobin 140 g/L 120-160\nPotassium 4.7 mmol/L 3.5-5.1'
        (accepted, held), used = self.read([first] + ['Hemoglobin 149 g/L 120-160\nPotassium 4.1 mmol/L 3.5-5.1'] * 5, second)
        self.assertEqual([row['value'] for row in accepted], [140])
        self.assertEqual([row['name'] for row in held], ['Potassium (K+)'])
        self.assertEqual(len(used), 6)


if __name__ == '__main__':
    unittest.main()

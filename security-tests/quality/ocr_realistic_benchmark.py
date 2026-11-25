"""Realistic synthetic lab-report benchmark for the document reader.

Generates complete multi-row CBC/chemistry reports in several table layouts,
fonts and capture conditions (text PDF, scanned PDF, phone-style photo), with
known ground truth, then scores them with the existing ocr_benchmark metrics.

Synthetic data only. Results describe these generated layouts, not real
clinic documents.

Usage:
  backend-api/venv/Scripts/python.exe security-tests/quality/ocr_realistic_benchmark.py \
      --directory OUT_DIR --output report.json [--reports 60] [--seed 7]
"""
import argparse
import io
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ocr_benchmark as bench  # noqa: E402
from clinical_core.ocr import canonical_lab_name  # noqa: E402

# (printed label, unit, reference range, low, high, decimals)
CBC_SI = [
    ('Hemoglobin', 'g/L', '120-160', 120, 160, 0),
    ('Hematocrit', '%', '37-47', 37, 47, 1),
    ('RBC', 'x10^12/L', '4.20-5.40', 4.2, 5.4, 2),
    ('WBC', 'x10^9/L', '4.5-11.0', 4.5, 11.0, 1),
    ('Platelet Count', 'x10^9/L', '150-450', 150, 450, 0),
    ('MCV', 'fL', '80-100', 80, 100, 1),
    ('MCH', 'pg', '27-33', 27, 33, 1),
    ('MCHC', 'g/dL', '32-36', 32, 36, 1),
    ('RDW', '%', '11.5-14.5', 11.5, 14.5, 1),
    ('Neutrophils', '%', '50-70', 50, 70, 0),
    ('Lymphocytes', '%', '20-40', 20, 40, 0),
    ('Monocytes', '%', '2-8', 2, 8, 0),
    ('Eosinophils', '%', '1-4', 1, 4, 0),
    ('Basophils', '%', '0-1', 0, 1, 0),
]
CBC_US = [
    ('Hemoglobin', 'g/dL', '12.0-16.0', 12.0, 16.0, 1),
    ('Hematocrit', '%', '36-46', 36, 46, 1),
    ('RBC', 'M/uL', '4.20-5.40', 4.2, 5.4, 2),
    ('WBC', 'K/uL', '4.5-11.0', 4.5, 11.0, 1),
    ('Platelet Count', 'K/uL', '150-450', 150, 450, 0),
    ('MCV', 'fL', '80-100', 80, 100, 1),
    ('MCH', 'pg', '27-33', 27, 33, 1),
    ('MCHC', 'g/dL', '32-36', 32, 36, 1),
    ('RDW', '%', '11.5-14.5', 11.5, 14.5, 1),
    ('Neutrophils', '%', '40-70', 40, 70, 0),
    ('Lymphocytes', '%', '20-45', 20, 45, 0),
]
CHEM_SI = [
    ('Fasting Blood Glucose', 'mmol/L', '3.9-6.1', 3.9, 6.1, 2),
    ('Creatinine', 'umol/L', '53-115', 53, 115, 0),
    ('BUN', 'mmol/L', '2.5-7.1', 2.5, 7.1, 2),
    ('Uric Acid', 'umol/L', '150-420', 150, 420, 0),
    ('Total Cholesterol', 'mmol/L', '3.00-5.20', 3.0, 5.2, 2),
    ('Triglycerides', 'mmol/L', '0.40-1.70', 0.4, 1.7, 2),
    ('HDL Cholesterol', 'mmol/L', '0.90-1.60', 0.9, 1.6, 2),
    ('LDL Cholesterol', 'mmol/L', '1.50-3.40', 1.5, 3.4, 2),
    ('SGPT', 'U/L', '0-40', 0, 40, 0),
    ('SGOT', 'U/L', '0-37', 0, 37, 0),
    ('Sodium', 'mmol/L', '135-145', 135, 145, 0),
    ('Potassium', 'mmol/L', '3.5-5.1', 3.5, 5.1, 1),
    ('Chloride', 'mmol/L', '98-107', 98, 107, 0),
    ('HbA1c', '%', '4.0-5.6', 4.0, 5.6, 1),
]
CHEM_US = [
    ('Glucose', 'mg/dL', '70-99', 70, 99, 0),
    ('Creatinine', 'mg/dL', '0.70-1.30', 0.7, 1.3, 2),
    ('BUN', 'mg/dL', '7-20', 7, 20, 0),
    ('Total Cholesterol', 'mg/dL', '125-200', 125, 200, 0),
    ('Triglycerides', 'mg/dL', '0-150', 0, 150, 0),
    ('ALT', 'U/L', '7-56', 7, 56, 0),
    ('AST', 'U/L', '10-40', 10, 40, 0),
    ('Sodium', 'mEq/L', '135-145', 135, 145, 0),
    ('Potassium', 'mEq/L', '3.5-5.0', 3.5, 5.0, 1),
]
PANELS = [('COMPLETE BLOOD COUNT', CBC_SI), ('COMPLETE BLOOD COUNT', CBC_US),
          ('CLINICAL CHEMISTRY', CHEM_SI), ('BLOOD CHEMISTRY', CHEM_US)]

PIL_FONTS = ['arial.ttf', 'times.ttf', 'cour.ttf', 'calibri.ttf', 'verdana.ttf', 'tahoma.ttf']
PDF_FONTS = ['helv', 'tiro', 'cour']
LAYOUTS = ['result-unit-range', 'result-flag-unit-range', 'range-before-result']


def canonical_name(label):
    return canonical_lab_name(label)


def make_value(rng, low, high, decimals):
    span = high - low
    roll = rng.random()
    if roll < 0.75:
        value = rng.uniform(low, high)
    elif roll < 0.88:
        value = rng.uniform(high, high + span * 0.6)
    else:
        value = rng.uniform(max(0, low - span * 0.5), low) if low > 0 else rng.uniform(high, high + span * 0.3)
    text = f'{value:.{decimals}f}'
    flag = 'H' if float(text) > high else 'L' if float(text) < low else ''
    return text, flag


def make_report(rng, index):
    title, panel = rng.choice(PANELS)
    count = rng.randint(max(6, len(panel) - 5), len(panel))
    rows = sorted(rng.sample(range(len(panel)), count))
    layout = rng.choice(LAYOUTS)
    entries = []
    for i in rows:
        label, unit, ref, low, high, decimals = panel[i]
        value, flag = make_value(rng, low, high, decimals)
        entries.append(dict(label=label, unit=unit, ref=ref, value=value, flag=flag))
    header = [
        'SYNTHETIC DIAGNOSTIC LABORATORY',
        f'Patient: Synthetic Patient {index:03d}',
        f'Patient ID: SYN-{index:05d}',
        f'Collected: 2026-0{rng.randint(1, 9)}-{rng.randint(10, 28)}',
        '',
        title,
    ]
    if layout == 'range-before-result':
        columns = ['TEST', 'UNIT', 'REFERENCE RANGE', 'RESULT']
        cells = [[e['label'], e['unit'], e['ref'], e['value']] for e in entries]
    elif layout == 'result-flag-unit-range':
        columns = ['TEST', 'RESULT', 'FLAG', 'UNIT', 'REFERENCE RANGE']
        cells = [[e['label'], e['value'], e['flag'], e['unit'], e['ref']] for e in entries]
    else:
        columns = ['TEST', 'RESULT', 'UNIT', 'REFERENCE RANGE']
        cells = [[e['label'], e['value'], e['unit'], e['ref']] for e in entries]
    expected = [dict(name=canonical_name(e['label']), value=float(e['value']), unit=e['unit'],
                     referenceRange=e['ref'], page=1) for e in entries]
    return dict(header=header, columns=columns, cells=cells, layout=layout), expected


def column_positions(columns, scale):
    widths = {'TEST': 260, 'RESULT': 120, 'FLAG': 70, 'UNIT': 140, 'REFERENCE RANGE': 200}
    xs, x = [], 0
    for name in columns:
        xs.append(x)
        x += widths[name]
    return [round(v * scale) for v in xs]


def render_text_pdf(doc, path, rng):
    import fitz
    font = rng.choice(PDF_FONTS)
    with fitz.open() as pdf:
        page = pdf.new_page()
        y = 60
        for line in doc['header']:
            if line:
                page.insert_text((40, y), line, fontsize=11, fontname=font)
            y += 16
        y += 6
        xs = column_positions(doc['columns'], 0.6)
        for x, name in zip(xs, doc['columns']):
            page.insert_text((40 + x, y), name, fontsize=9, fontname=font)
        y += 18
        for row in doc['cells']:
            for x, cell in zip(xs, row):
                if cell:
                    page.insert_text((40 + x, y), cell, fontsize=10, fontname=font)
            y += 16
        pdf.save(path)


def render_image(doc, rng):
    from PIL import Image, ImageDraw, ImageFont
    font_name = rng.choice(PIL_FONTS)
    size = rng.randint(26, 34)
    font = ImageFont.truetype('C:/Windows/Fonts/' + font_name, size)
    small = ImageFont.truetype('C:/Windows/Fonts/' + font_name, size - 4)
    xs = column_positions(doc['columns'], size / 20)
    width = 120 + xs[-1] + size * 9
    height = 140 + (len(doc['header']) + len(doc['cells']) + 3) * int(size * 1.7)
    image = Image.new('RGB', (width, height), 'white')
    draw = ImageDraw.Draw(image)
    y = 70
    for line in doc['header']:
        if line:
            draw.text((60, y), line, font=font, fill='black')
        y += int(size * 1.6)
    y += size // 2
    for x, name in zip(xs, doc['columns']):
        draw.text((60 + x, y), name, font=small, fill='black')
    y += int(size * 1.5)
    draw.line((50, y - 6, width - 50, y - 6), fill='black', width=2)
    for row in doc['cells']:
        for x, cell in zip(xs, row):
            if cell:
                draw.text((60 + x, y), cell, font=font, fill='black')
        y += int(size * 1.7)
    return image, font_name


def degrade_photo(image, rng):
    from PIL import Image, ImageFilter, ImageEnhance
    import numpy as np
    angle = rng.uniform(-2.5, 2.5)
    image = image.rotate(angle, expand=True, fillcolor=(235, 233, 228), resample=Image.Resampling.BICUBIC)
    array = np.asarray(image).astype('float32')
    h, w = array.shape[:2]
    # Uneven lighting: a soft horizontal/vertical gradient, like a phone shadow.
    gx = np.linspace(rng.uniform(0.8, 1.0), rng.uniform(0.9, 1.05), w)[None, :, None]
    gy = np.linspace(rng.uniform(0.85, 1.0), rng.uniform(0.9, 1.05), h)[:, None, None]
    array = array * gx * gy
    nprng = np.random.default_rng(rng.randint(0, 2**31))
    array += nprng.normal(0, rng.uniform(3, 9), array.shape)
    image = Image.fromarray(np.clip(array, 0, 255).astype('uint8'))
    image = image.filter(ImageFilter.GaussianBlur(rng.uniform(0.4, 1.1)))
    image = ImageEnhance.Contrast(image).enhance(rng.uniform(0.75, 1.0))
    buffer = io.BytesIO()
    image.save(buffer, format='JPEG', quality=rng.randint(55, 85))
    return buffer.getvalue(), angle


def build(directory, reports, seed):
    rng = random.Random(seed)
    cases, sources = [], {}
    kinds = ['text-pdf'] * 1 + ['scanned-pdf'] * 1 + ['photo'] * 2
    for index in range(1, reports + 1):
        kind = kinds[(index - 1) % len(kinds)]
        doc, expected = make_report(rng, index)
        case_id = f'{kind}-{index:03d}'
        meta = {'layout': doc['layout'], 'kind': kind}
        if kind == 'text-pdf':
            path = directory / f'{case_id}.pdf'
            render_text_pdf(doc, path, rng)
        else:
            image, font_name = render_image(doc, rng)
            meta['font'] = font_name
            if kind == 'scanned-pdf':
                import fitz
                buffer = io.BytesIO()
                image.convert('L').save(buffer, format='PNG')
                path = directory / f'{case_id}.pdf'
                with fitz.open() as pdf:
                    ratio = image.height / image.width
                    page = pdf.new_page(width=612, height=612 * ratio)
                    page.insert_image(page.rect, stream=buffer.getvalue())
                    pdf.save(path)
            else:
                data, angle = degrade_photo(image, rng)
                meta['tiltDegrees'] = round(angle, 2)
                path = directory / f'{case_id}.jpg'
                path.write_bytes(data)
        sources[case_id] = path
        cases.append(dict(id=case_id, filename=path.name, expected=expected, meta=meta))
    return cases, sources


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--directory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--reports', type=int, default=60)
    parser.add_argument('--seed', type=int, default=7)
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=False)
    cases, sources = build(args.directory, args.reports, args.seed)
    # Generated synthetic sources are a controlled local input, like the
    # built-in synthetic cases; the renderer just returns the prepared file.
    bench.render = lambda case, directory: sources[case['id']]
    import services.document_processing as reader
    original_reader, readings = reader.read_saved_document, {}
    def recording_reader(filename, cleared_source=None):
        result = original_reader(filename, cleared_source=cleared_source)
        readings[filename] = result
        return result
    reader.read_saved_document = recording_reader
    try:
        report = bench.run(cases, args.directory, render_sources=True,
                           dataset={'kind': 'synthetic-realistic-layouts', 'seed': args.seed, 'reports': args.reports})
    finally:
        reader.read_saved_document = original_reader
    by_case = {c['id']: c for c in cases}
    automatic = {}
    for outcome in report['cases']:
        case = by_case[outcome['id']]
        outcome['meta'] = case['meta']
        acceptance = (readings.get(case['filename']) or {}).get('automaticAcceptance') or {}
        rows = acceptance.get('rows') or [] if acceptance.get('eligible') else []
        match = bench.exact_observations(case['expected'], rows)
        outcome['automaticMatch'] = match
        outcome['automaticHeldBack'] = [h.get('reason') for h in acceptance.get('heldBack') or []]
        for key in (case['meta']['kind'], 'all'):
            totals = automatic.setdefault(key, {'expected': 0, 'extracted': 0, 'exactMatches': 0})
            for field in totals:
                totals[field] += match[field]
    for totals in automatic.values():
        totals['wrong'] = totals['extracted'] - totals['exactMatches']
        totals['precision'] = totals['exactMatches'] / totals['extracted'] if totals['extracted'] else None
        totals['coverage'] = totals['exactMatches'] / totals['expected'] if totals['expected'] else None
    report['automaticVerification'] = {
        'meaning': 'Rows that would enter the chart without manual review. precision = correct / accepted; '
                   'coverage = correct accepted / all expected rows.',
        'target': bench.EXACT_MATCH_TARGET, 'byKind': automatic}
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2, allow_nan=False, default=str)
    print(json.dumps({'allExtracted': report['observationMatch'], 'automaticVerification': automatic}, indent=1))


if __name__ == '__main__':
    main()

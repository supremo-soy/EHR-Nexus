"""Philippine-style synthetic lab-report benchmark for the document reader.

Draws whole A4 reports the way local laboratories print them (Segmenters, FBS, SGPT/ALT, two test columns,
conventional and SI results, urinalysis, fecalysis, serology, starred abnormal results) and then captures
them the way people send them: text PDFs, clean and faint scans, phone photos at an angle or in shadow,
photos compressed by a chat app, and photos taken sideways or upside down. Every value is known, so each
row can be scored.

Synthetic data only: it measures these drawings, not real clinic reports (for those, use
ocr_real_report_check.py). Keep one seed for development and another, unused while building, for reporting.

Usage:
  backend-api/venv/Scripts/python.exe security-tests/quality/ocr_ph_benchmark.py --directory OUT_DIR \
      --output report.json [--reports 54] [--seed 101] [--processes 3]
"""
import argparse
import io
import json
import os
import random
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(os.getenv('OCR_BENCHMARK_ROOT') or Path(__file__).resolve().parents[2])  # another checkout can be compared
sys.path[:0] = [str(ROOT / 'backend-api'), str(ROOT)]
FONTS = 'C:/Windows/Fonts/'
FACES = ['arial.ttf', 'calibri.ttf', 'times.ttf', 'verdana.ttf', 'tahoma.ttf', 'cour.ttf', 'consola.ttf', 'segoeui.ttf', 'georgia.ttf']

# printed label -> (name in the chart, unit, low, high, decimals). A unit of '' is a result without a unit.
CBC = [('Hemoglobin', 'Hemoglobin (Hgb)', 'g/L', 120, 160, 0), ('Hematocrit', 'Hematocrit (Hct)', 'L/L', .37, .47, 2),
       ('RBC Count', 'Red Blood Cell (RBC)', 'x10^12/L', 4.2, 5.4, 2), ('WBC Count', 'White Blood Cell (WBC)', 'x10^9/L', 4.5, 11.0, 1),
       ('Platelet Count', 'Platelets (PLT)', 'x10^9/L', 150, 450, 0), ('MCV', 'Mean Corpuscular Volume (MCV)', 'fL', 80, 100, 1),
       ('MCH', 'Mean Corpuscular Hemoglobin (MCH)', 'pg', 27, 33, 1),
       ('MCHC', 'Mean Corpuscular Hemoglobin Concentration (MCHC)', 'g/L', 320, 360, 0), ('RDW-CV', 'Red Cell Distribution Width (RDW)', '%', 11.5, 14.5, 1)]
DIFF = [('Segmenters', 'Neutrophils', '', .50, .70, 2), ('Lymphocytes', 'Lymphocytes', '', .20, .40, 2), ('Monocytes', 'Monocytes', '', .02, .08, 2),
        ('Eosinophils', 'Eosinophils', '', .01, .04, 2), ('Basophils', 'Basophils', '', 0, .01, 2)]
DIFF_PERCENT = [(a, b, '%', lo * 100, hi * 100, 0) for a, b, _, lo, hi, _ in DIFF]
CHEM = [('FBS', 'Fasting Blood Glucose', 'mmol/L', 3.89, 5.83, 2), ('BUN', 'Blood Urea Nitrogen (BUN)', 'mmol/L', 2.5, 7.1, 2),
        ('Creatinine', 'Serum Creatinine', 'umol/L', 53, 115, 0), ('Blood Uric Acid', 'Uric Acid', 'umol/L', 150, 420, 0),
        ('Total Cholesterol', 'Total Cholesterol', 'mmol/L', 3.1, 5.2, 2), ('Triglycerides', 'Triglycerides', 'mmol/L', .4, 1.7, 2),
        ('HDL', 'High-Density Lipoprotein (HDL)', 'mmol/L', .9, 1.6, 2), ('LDL', 'Low-Density Lipoprotein (LDL)', 'mmol/L', 1.5, 3.4, 2),
        ('VLDL', 'VLDL Cholesterol', 'mmol/L', .1, 1.0, 2), ('SGPT/ALT', 'Alanine Aminotransferase (ALT)', 'U/L', 0, 41, 1),
        ('SGOT/AST', 'Aspartate Aminotransferase (AST)', 'U/L', 0, 38, 1), ('HbA1c', 'Hemoglobin A1c (HbA1c)', '%', 4.0, 5.6, 1)]
LIVER = [('Alkaline Phosphatase', 'Alkaline Phosphatase (ALP)', 'U/L', 40, 129, 0), ('Total Bilirubin', 'Total Bilirubin', 'umol/L', 3.4, 20.5, 1),
         ('Direct Bilirubin', 'Direct Bilirubin', 'umol/L', .5, 5.1, 1), ('Indirect Bilirubin', 'Indirect Bilirubin', 'umol/L', 1.0, 15.4, 1),
         ('Total Protein', 'Total Protein', 'g/L', 64, 83, 1), ('Albumin', 'Albumin', 'g/L', 35, 52, 1), ('Globulin', 'Globulin', 'g/L', 20, 35, 1),
         ('A/G Ratio', 'Albumin/Globulin Ratio', '', 1.1, 2.5, 2), ('LDH', 'Lactate Dehydrogenase (LDH)', 'U/L', 135, 225, 0),
         ('Amylase', 'Amylase', 'U/L', 28, 100, 0), ('Lipase', 'Lipase', 'U/L', 13, 60, 0)]
ELECTRO = [('Sodium', 'Sodium (Na+)', 'mmol/L', 136, 145, 1), ('Potassium', 'Potassium (K+)', 'mmol/L', 3.5, 5.1, 2),
           ('Chloride', 'Chloride', 'mmol/L', 98, 107, 1), ('Ionized Calcium', 'Ionized Calcium', 'mmol/L', 1.13, 1.32, 2),
           ('Magnesium', 'Magnesium', 'mmol/L', .66, 1.07, 2), ('Phosphorus', 'Phosphorus', 'mmol/L', .81, 1.45, 2)]
THYROID = [('TSH', 'Thyroid Stimulating Hormone (TSH)', 'uIU/mL', .27, 4.2, 2), ('FT4', 'Free T4 (FT4)', 'pmol/L', 12.0, 22.0, 2), ('FT3', 'Free T3 (FT3)', 'pmol/L', 3.1, 6.8, 2)]
COAG = [('Prothrombin Time', 'Prothrombin Time (PT)', 'sec', 11.0, 13.5, 1), ('INR', 'INR', '', .8, 1.2, 2), ('aPTT', 'Activated PTT (aPTT)', 'sec', 25.0, 35.0, 1)]
IMMUNO = [('ESR', 'Erythrocyte Sedimentation Rate (ESR)', 'mm/hr', 0, 20, 0), ('CRP', 'C-Reactive Protein (CRP)', 'mg/L', 0, 5.0, 1), ('Ferritin', 'Ferritin', 'ng/mL', 30, 400, 1),
          ('PSA', 'Prostate Specific Antigen (PSA)', 'ng/mL', 0, 4.0, 2), ('CEA', 'Carcinoembryonic Antigen (CEA)', 'ng/mL', 0, 5.0, 2), ('CA 125', 'CA-125', 'U/mL', 0, 35.0, 1),
          ('Procalcitonin', 'Procalcitonin', 'ng/mL', 0, .5, 2), ('Vitamin D', 'Vitamin D (25-OH)', 'ng/mL', 30, 100, 1)]
URINE = [('Color', 'Urine Color', ['Yellow', 'Light Yellow', 'Amber', 'Straw']), ('Transparency', 'Urine Transparency', ['Clear', 'Slightly Hazy', 'Hazy', 'Turbid']),
         ('pH', 'Urine pH', ['5.0', '6.0', '6.5', '7.0']), ('Specific Gravity', 'Urine Specific Gravity', ['1.005', '1.010', '1.015', '1.020', '1.030']),
         ('Protein', 'Urine Protein', ['Negative', 'Trace', '+1', '+2']), ('Glucose', 'Urine Glucose', ['Negative', 'Trace', '+1', '+3']),
         ('Pus Cells', 'Urine Pus Cells', ['0-2 /hpf', '2-4 /hpf', '5-10 /hpf', '15-20 /hpf', 'TNTC']), ('RBC', 'Urine RBC', ['0-1 /hpf', '0-2 /hpf', '3-5 /hpf', '10-15 /hpf']),
         ('Epithelial Cells', 'Urine Epithelial Cells', ['Rare', 'Few', 'Moderate', 'Many']), ('Bacteria', 'Urine Bacteria', ['Rare', 'Few', 'Moderate', 'Many']),
         ('Mucus Threads', 'Urine Mucus Threads', ['Rare', 'Few', 'Moderate'])]
STOOL = [('Color', 'Stool Color', ['Brown', 'Yellow', 'Greenish']), ('Consistency', 'Stool Consistency', ['Formed', 'Soft', 'Watery', 'Mucoid']),
         ('Pus Cells', 'Stool Pus Cells', ['0-2 /hpf', '1-3 /hpf', '10-15 /hpf']), ('RBC', 'Stool RBC', ['0-1 /hpf', '0-2 /hpf', '4-6 /hpf']),
         ('Ova/Parasites', 'Stool Ova/Parasites', ['No ova or parasite seen', 'None seen'])]
SERO = [('Dengue NS1 Antigen', 'Dengue NS1 Antigen', ['Negative', 'Positive']), ('Dengue IgM', 'Dengue IgM', ['Negative', 'Positive']), ('Dengue IgG', 'Dengue IgG', ['Negative', 'Positive']),
        ('HBsAg', 'HBsAg', ['Nonreactive', 'Reactive']), ('Anti-HCV', 'Anti-HCV', ['Nonreactive', 'Reactive']), ('RPR', 'RPR/VDRL', ['Nonreactive', 'Reactive'])]
# The second unit some laboratories print beside the first: (factor, unit, decimals).
CONVENTIONAL = {'FBS': (18.016, 'mg/dL', 0), 'BUN': (1 / .357, 'mg/dL', 1), 'Creatinine': (1 / 88.4, 'mg/dL', 2), 'Blood Uric Acid': (1 / 59.48, 'mg/dL', 1),
                'Total Cholesterol': (38.67, 'mg/dL', 0), 'Triglycerides': (88.57, 'mg/dL', 0), 'HDL': (38.67, 'mg/dL', 0), 'LDL': (38.67, 'mg/dL', 0)}
KINDS = ['text-pdf', 'scan', 'faint-scan', 'photo', 'photo-angle', 'photo-shadow', 'photo-chat', 'photo-sideways', 'photo-upside-down']


def number(rng, low, high, decimals):
    span, roll = high - low, rng.random()
    value = rng.uniform(low, high) if roll < .7 else rng.uniform(high, high + span * .7) if roll < .87 else rng.uniform(max(0, low - span * .4), low)
    text = f'{value:.{decimals}f}'
    return text, 'H' if float(text) > high else 'L' if float(text) < low else ''


def numeric_rows(rng, panel):
    rows = []
    for label, name, unit, low, high, decimals in panel:
        text, flag = number(rng, low, high, decimals)
        places = max(decimals, 0)
        rows.append({'label': label, 'name': name, 'value': text, 'flag': flag, 'unit': unit, 'ref': f'{low:.{places}f}-{high:.{places}f}'})
    return rows


def make_report(rng):
    """Sections of rows plus the expected chart rows."""
    kind = rng.choice(['cbc', 'cbc', 'chem', 'chem', 'liver', 'special', 'urine', 'multi'])
    sections = []

    def some(panel, least):
        keep = sorted(rng.sample(range(len(panel)), rng.randint(min(least, len(panel)), len(panel))))
        return [panel[i] for i in keep]
    if kind in ('cbc', 'multi'):
        diff = DIFF if rng.random() < .5 else DIFF_PERCENT
        left, right = numeric_rows(rng, some(CBC, 6)), numeric_rows(rng, diff)
        sections.append(('HEMATOLOGY', left + right, (left, right) if rng.random() < .45 else None))
    if kind == 'chem':
        sections.append(('CLINICAL CHEMISTRY', numeric_rows(rng, some(CHEM, 6)), None))
        if rng.random() < .4:
            sections.append(('ELECTROLYTES', numeric_rows(rng, some(ELECTRO, 3)), None))
    if kind == 'liver':
        sections.append(('CLINICAL CHEMISTRY', numeric_rows(rng, some(LIVER, 6)), None))
    if kind == 'special':
        sections.append(('IMMUNOLOGY', numeric_rows(rng, some(THYROID + IMMUNO, 4)), None))
        if rng.random() < .5:
            sections.append(('COAGULATION', numeric_rows(rng, COAG), None))
    if kind in ('urine', 'multi'):
        sections.append(('URINALYSIS', [{'label': a, 'name': b, 'value': rng.choice(c), 'text': True} for a, b, c in some(URINE, 7)], None))
        if kind == 'urine' and rng.random() < .5:
            sections.append(('FECALYSIS', [{'label': a, 'name': b, 'value': rng.choice(c), 'text': True} for a, b, c in STOOL], None))
    if kind == 'special' and rng.random() < .4:
        sections.append(('SEROLOGY', [{'label': a, 'name': b, 'value': rng.choice(c), 'text': True} for a, b, c in some(SERO, 3)], None))
    layout = rng.choice(['result-unit-range', 'result-range-unit', 'dual-unit', 'colon', 'boxed', 'starred', 'flag-column'])
    expected = [{'name': row['name'], 'value': row['value'], 'unit': row.get('unit') or None, 'referenceRange': row.get('ref'), 'text': bool(row.get('text'))}
                for _, rows, _ in sections for row in rows]
    return {'sections': sections, 'layout': layout}, expected


def cells_for(row, layout):
    """Cells of one printed row as (column, text)."""
    if row.get('text'):
        return [(0, row['label']), (1, row['value'])] if layout != 'colon' else [(0, row['label'] + ' :'), (1, row['value'])]
    value, flag, unit, ref = row['value'], row['flag'], row['unit'], row['ref']
    if layout == 'colon':
        return [(0, row['label'] + ' :'), (1, f'{value} {unit}'.strip() + f'  ({ref})')]
    if layout == 'result-range-unit':
        return [(0, row['label']), (1, value), (2, ref), (3, unit)]
    if layout == 'dual-unit' and row['label'] in CONVENTIONAL:
        factor, second, decimals = CONVENTIONAL[row['label']]
        low, high = (float(x) * factor for x in ref.split('-'))
        return [(0, row['label']), (1, value), (2, unit), (3, ref), (4, f'{float(value) * factor:.{decimals}f}'), (5, second), (6, f'{low:.{decimals}f}-{high:.{decimals}f}')]
    if layout == 'starred':
        return [(0, row['label']), (1, ('*' + value) if flag else value), (2, unit), (3, ref)]
    if layout == 'flag-column':
        return [(0, row['label']), (1, value), (2, flag), (3, unit), (4, ref)]
    return [(0, row['label']), (1, value), (2, unit), (3, ref)]


COLUMNS = {'result-unit-range': [0, .36, .52, .70], 'result-range-unit': [0, .36, .54, .78], 'dual-unit': [0, .26, .36, .48, .65, .75, .86], 'colon': [0, .34],
           'boxed': [0, .36, .54, .72], 'starred': [0, .36, .52, .70], 'flag-column': [0, .36, .48, .56, .74]}
HEADERS = {'result-unit-range': ['TEST', 'RESULT', 'UNIT', 'REFERENCE RANGE'], 'result-range-unit': ['TEST', 'RESULT', 'REFERENCE RANGE', 'UNIT'],
           'dual-unit': ['TEST', 'RESULT', 'SI UNIT', 'RANGE', 'RESULT', 'CONV', 'RANGE'], 'colon': None, 'boxed': ['EXAMINATION', 'RESULT', 'UNIT', 'NORMAL VALUES'],
           'starred': ['TEST', 'RESULT', 'UNIT', 'REFERENCE RANGE'], 'flag-column': ['TEST', 'RESULT', 'FLAG', 'UNIT', 'REFERENCE RANGE']}


def page_plan(doc, rng):
    """Everything on the page as (x fraction, y points, text, style) and ruled lines, in A4 points."""
    items, lines = [], []
    items.append((.5, 40, 'SAN SINTETIKO DIAGNOSTIC LABORATORY', 'title'))
    items.append((.5, 56, '123 Sample Street, Quezon City   Tel. (02) 8123-4567', 'center'))
    y = 84
    items += [(.07, y, 'Patient Name: DELA CRUZ, SYNTHETIC', 'text'), (.62, y, f'Age/Sex: {rng.randint(18, 80)} / {rng.choice("MF")}', 'text')]
    items += [(.07, y + 15, f'Requesting Physician: DR. SAMPLE', 'text'), (.62, y + 15, f'Date: 0{rng.randint(1, 9)}/{rng.randint(10, 28)}/2026', 'text')]
    lines.append((.06, y + 24, .94, y + 24))
    y += 46
    step = rng.choice([15, 16, 18])
    for title, rows, pair in doc['sections']:
        items.append((.5, y, title, 'section')); y += step + 4
        textual = bool(rows[0].get('text'))
        if pair and doc['layout'] not in ('dual-unit', 'colon'):
            # Two blocks side by side: a common CBC layout.
            left, right = pair
            for block, x0 in ((left, .07), (right, .54)):
                for i, row in enumerate(block):
                    for x, text in zip((0, .20, .265, .33) if block is left else (0, .17, .235, .28), [row['label'], row['value'], row['unit'], row['ref']]):
                        if text:
                            items.append((x0 + x, y + i * step, text, 'text'))
            y += step * max(len(left), len(right)) + 10
            continue
        columns = COLUMNS[doc['layout']]
        header = HEADERS[doc['layout']]
        if header and not textual:
            for x, text in zip(columns, header):
                items.append((.07 + x * .87, y, text, 'small'))
            y += step
        top = y - step * .75
        for row in rows:
            for column, text in cells_for(row, doc['layout']):
                if text:
                    items.append((.07 + columns[min(column, len(columns) - 1)] * .87, y, text, 'text'))
            y += step
        if doc['layout'] == 'boxed' and not textual:
            for i in range(len(rows) + 1):
                lines.append((.06, top + i * step, .95, top + i * step))
            for x in [0] + columns[1:]:
                lines.append((.06 + x * .87, top, .06 + x * .87, top + len(rows) * step))
            lines.append((.95, top, .95, top + len(rows) * step))
        y += 10
    items += [(.10, 760, 'MARIA SAMPLE, RMT', 'text'), (.62, 760, 'JUAN SAMPLE, MD, FPSP', 'text'), (.10, 774, 'Medical Technologist', 'small'), (.62, 774, 'Pathologist', 'small')]
    return items, lines


def draw_pdf(plan, path, rng):
    import fitz
    face = rng.choice(['helv', 'tiro', 'cour'])
    items, lines = plan
    with fitz.open() as pdf:
        page = pdf.new_page(width=595, height=842)
        for x, y, text, style in items:
            size = {'title': 14, 'section': 11, 'small': 8}.get(style, 10)
            left = x * 595 - (fitz.get_text_length(text, face, size) / 2 if style in ('title', 'center', 'section') else 0)
            page.insert_text((left, y), text, fontsize=size, fontname=face)
        for x1, y1, x2, y2 in lines:
            page.draw_line((x1 * 595, y1), (x2 * 595, y2), width=.6)
        pdf.save(path)


def draw_image(plan, rng, dpi):
    from PIL import Image, ImageDraw, ImageFont
    items, lines = plan
    k = dpi / 72
    face = rng.choice(FACES)
    bold = rng.random() < .25
    ink = rng.choice([(0, 0, 0), (0, 0, 0), (25, 25, 60), (60, 60, 60)])
    base = rng.choice([9.5, 10, 10.5, 11])
    fonts = {style: ImageFont.truetype(FONTS + face, max(8, round(size * k))) for style, size in (('title', 14), ('section', 11.5), ('small', 8), ('text', base), ('center', 9))}
    image = Image.new('RGB', (round(595 * k), round(842 * k)), 'white')
    draw = ImageDraw.Draw(image)
    for x1, y1, x2, y2 in lines:
        draw.line((x1 * 595 * k, y1 * k, x2 * 595 * k, y2 * k), fill=(90, 90, 90), width=max(1, round(k * .6)))
    for x, y, text, style in items:
        font = fonts.get(style, fonts['text'])
        left = x * image.width - (draw.textlength(text, font=font) / 2 if style in ('title', 'center', 'section') else 0)
        draw.text((left, y * k - font.size * .8), text, font=font, fill=ink, stroke_width=1 if bold and style == 'text' and dpi >= 180 else 0, stroke_fill=ink)
    # A signature scribble and a stamp near the bottom, as on real reports.
    points = [(image.width * (.64 + .02 * i), image.height * (.885 + rng.uniform(-.012, .012))) for i in range(9)]
    draw.line(points, fill=(20, 40, 140), width=max(2, round(k)))
    draw.ellipse((image.width * .40, image.height * .86, image.width * .54, image.height * .93), outline=(150, 40, 40), width=max(2, round(k)))
    return image


def perspective(image, rng, strength):
    """The page on a desk, photographed at an angle."""
    import numpy as np
    from PIL import Image
    w, h = image.size
    margin = round(max(w, h) * .10)
    desk = tuple(rng.randint(60, 150) for _ in range(3))
    canvas = Image.new('RGB', (w + 2 * margin, h + 2 * margin), desk)
    canvas.paste(image, (margin, margin))
    W, H = canvas.size
    jitter = lambda size: rng.uniform(0, strength) * size
    # Output corner -> source corner: enlarging the source quad tilts the page.
    quad = [(-jitter(W), -jitter(H)), (W + jitter(W), -jitter(H)), (W + jitter(W), H + jitter(H)), (-jitter(W), H + jitter(H))]
    matrix, target = [], []
    for (x, y), (u, v) in zip([(0, 0), (W, 0), (W, H), (0, H)], quad):
        matrix += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        target += [u, v]
    coefficients = np.linalg.solve(np.array(matrix, dtype='float64'), np.array(target, dtype='float64'))
    return canvas.transform((W, H), Image.Transform.PERSPECTIVE, tuple(coefficients), Image.Resampling.BICUBIC, fillcolor=desk)


def capture(image, kind, rng):
    """JPEG/PNG bytes for a capture condition."""
    import numpy as np
    from PIL import Image, ImageEnhance, ImageFilter
    nprng = np.random.default_rng(rng.randint(0, 2 ** 31))
    if kind in ('photo', 'photo-sideways', 'photo-upside-down'):
        image = image.rotate(rng.uniform(-2.5, 2.5), expand=True, fillcolor=(228, 226, 220), resample=Image.Resampling.BICUBIC)
    elif kind in ('photo-angle', 'photo-chat'):
        image = perspective(image.rotate(rng.uniform(-3, 3), expand=True, fillcolor=(120, 110, 100), resample=Image.Resampling.BICUBIC) if kind == 'photo-angle' else image, rng, .06 if kind == 'photo-angle' else .02)
    elif kind == 'photo-shadow':
        image = image.rotate(rng.uniform(-2, 2), expand=True, fillcolor=(228, 226, 220), resample=Image.Resampling.BICUBIC)
    array = np.asarray(image).astype('float32')
    h, w = array.shape[:2]
    if kind.startswith('photo'):
        gx = np.linspace(rng.uniform(.82, 1), rng.uniform(.9, 1.04), w)[None, :, None]
        gy = np.linspace(rng.uniform(.85, 1), rng.uniform(.9, 1.04), h)[:, None, None]
        array = array * gx * gy
    if kind == 'photo-shadow':
        xs, ys = np.meshgrid(np.arange(w), np.arange(h))
        edge = xs + (ys - h / 2) * rng.uniform(-.3, .3) - w * rng.uniform(.3, .7)
        shade = 1 - rng.uniform(.35, .5) / (1 + np.exp(-edge / (w * .015)))
        array *= shade[:, :, None].astype('float32')
    if kind == 'faint-scan':
        array = 255 - (255 - array) * rng.uniform(.35, .5)
    array += nprng.normal(0, rng.uniform(2, 4) if 'scan' in kind else rng.uniform(4, 9), array.shape)
    image = Image.fromarray(np.clip(array, 0, 255).astype('uint8'))
    if kind.startswith('photo'):
        image = image.filter(ImageFilter.GaussianBlur(rng.uniform(.5, 1.1)))
        image = ImageEnhance.Contrast(image).enhance(rng.uniform(.78, 1.0))
    elif 'scan' in kind:
        image = image.rotate(rng.uniform(-.8, .8), fillcolor=(255, 255, 255), resample=Image.Resampling.BICUBIC).convert('L')
    quality = rng.randint(60, 85)
    if kind == 'photo-chat':
        scale = rng.choice([1280, 1440, 1600]) / max(image.size)
        image = image.resize((round(image.width * scale), round(image.height * scale)), Image.Resampling.BILINEAR)
        quality = rng.randint(45, 65)
    if kind == 'photo-sideways':
        image = image.rotate(rng.choice([90, 270]), expand=True)
    if kind == 'photo-upside-down':
        image = image.rotate(180, expand=True)
    buffer = io.BytesIO()
    image.save(buffer, format='JPEG', quality=quality)
    return buffer.getvalue()


def build(directory, reports, seed):
    cases = []
    for index in range(reports):
        rng = random.Random(f'{seed}:{index}')
        kind = KINDS[index % len(KINDS)]
        doc, expected = make_report(rng)
        plan = page_plan(doc, rng)
        path = directory / f'{index:03d}-{kind}.{"pdf" if kind in ("text-pdf", "scan", "faint-scan") else "jpg"}'
        if kind == 'text-pdf':
            draw_pdf(plan, path, rng)
        else:
            image = draw_image(plan, rng, 150 if kind == 'faint-scan' else 200)
            data = capture(image, kind, rng)
            if kind in ('scan', 'faint-scan'):
                import fitz
                with fitz.open() as pdf:
                    pdf.new_page(width=595, height=842).insert_image(fitz.Rect(0, 0, 595, 842), stream=data)
                    pdf.save(path)
            else:
                path.write_bytes(data)
        cases.append({'id': path.stem, 'file': path.name, 'kind': kind, 'layout': doc['layout'], 'sections': [s[0] for s in doc['sections']], 'expected': expected})
    return cases


def normal_unit(unit):
    text = re.sub(r'\s+', '', str(unit or '')).replace('µ', 'u').replace('μ', 'u').replace('×', 'x').replace('⁹', '9').replace('¹²', '12').replace('^', '').casefold()
    return {'l/l': 'l/l', 'seconds': 'sec', 'sec.': 'sec', 'secs': 'sec'}.get(text, text).lstrip('x')


def normal_value(value, text=False):
    raw = ' '.join(str(value).split()).casefold()
    if text:
        raw = re.sub(r'\s*/?\s*hpf$', '', raw).replace(' ', '')
        raw = re.sub(r'^\+([1-4])$', r'\1+', raw)
        raw = {'nonreactive': 'non-reactive', 'noovaorparasiteseen': 'noneseen'}.get(raw, raw)
    try:
        return format(float(raw), 'g')
    except ValueError:
        return raw


def score(case, rows):
    """Counts of right, wrong (same test, different value, unit or range) and extra rows."""
    result = Counter(expected=len(case['expected']), shown=len(rows))
    remaining = list(rows)
    details = []
    for wanted in case['expected']:
        same = [r for r in remaining if r.get('name') == wanted['name']]
        if not same:
            result['missing'] += 1
            details.append(('missing', wanted['name'], wanted['value'], None))
            continue
        row = same[0]
        remaining.remove(row)
        value = normal_value(row.get('value'), wanted['text']) == normal_value(wanted['value'], wanted['text'])
        unit = wanted['text'] or normal_unit(row.get('unit')) == normal_unit(wanted['unit'])
        reference = wanted['text'] or re.sub(r'\s', '', str(row.get('referenceRange') or '')).replace('–', '-') == (wanted['referenceRange'] or '')
        if value and unit and reference:
            result['right'] += 1
        else:
            result['wrong'] += 1
            if not value:
                result['wrongValue'] += 1
            details.append(('wrong', wanted['name'], [wanted['value'], wanted['unit'], wanted['referenceRange']], [row.get('value'), row.get('unit'), row.get('referenceRange')]))
    result['extra'] = len(remaining)
    details += [('extra', r.get('name'), None, [r.get('value'), r.get('unit')]) for r in remaining]
    return result, details


def read_case(args):
    directory, case = args
    os.environ['UPLOAD_FOLDER'] = str(directory)
    from services.document_processing import read_saved_document
    started = time.time()
    try:
        output = read_saved_document(case['file'], cleared_source=(Path(directory) / case['file']).read_bytes())
    except Exception as error:  # a failed report is a result, not a crash of the benchmark
        return {'id': case['id'], 'error': f'{type(error).__name__}: {error}'[:200], 'seconds': time.time() - started}
    acceptance = output['automaticAcceptance']
    return {'id': case['id'], 'ready': acceptance['rows'], 'held': acceptance['heldBack'], 'draft': output['biomarkers'],
            'unresolved': len(output['ocrProvenance']['unresolvedLines']), 'pages': output['ocrProvenance']['pages'], 'seconds': round(time.time() - started, 1)}


def summary(cases, outputs):
    by_id = {o['id']: o for o in outputs}
    totals = defaultdict(Counter)
    details = {}
    for case in cases:
        output = by_id[case['id']]
        ready, ready_details = score(case, output.get('ready') or [])
        draft, _ = score(case, output.get('draft') or [])
        # A held row still helps when one of the readings offered to the doctor is the right value.
        held = {h['name']: h for h in output.get('held') or []}
        offered = sum(1 for d in ready_details if d[0] == 'missing' and d[1] in held
                      and any(normal_value(o.get('value')) == normal_value(d[2]) for o in held[d[1]].get('readings') or []))
        for group in ('all', case['kind'], 'layout ' + case['layout']):
            row = totals[group]
            row['reports'] += 1
            row['expected'] += ready['expected']
            row['ready right'] += ready['right']
            row['ready wrong'] += ready['wrong']
            row['ready wrong value'] += ready['wrongValue']
            row['ready extra'] += ready['extra']
            row['held with the right value'] += offered
            row['first reading right'] += draft['right']
            row['failed'] += 'error' in output
            row['seconds'] += output['seconds']
        details[case['id']] = {'seconds': output['seconds'], 'error': output.get('error'), 'layout': case['layout'], 'ready': dict(ready), 'problems': ready_details,
                               'held': [(h['name'], h['reason'], h.get('sourceText')) for h in output.get('held') or []]}
    table = {}
    for group, row in totals.items():
        table[group] = {**row, 'ready coverage': round(row['ready right'] / row['expected'], 4), 'helped coverage': round((row['ready right'] + row['held with the right value']) / row['expected'], 4),
                        'ready precision': round(row['ready right'] / max(1, row['ready right'] + row['ready wrong'] + row['ready extra']), 4), 'seconds per report': round(row['seconds'] / row['reports'], 1)}
    return table, details


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--directory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--reports', type=int, default=54)
    parser.add_argument('--seed', type=int, default=101)
    parser.add_argument('--processes', type=int, default=3)
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    cases = build(args.directory, args.reports, args.seed)
    if args.processes > 1:
        import multiprocessing
        with multiprocessing.Pool(args.processes) as pool:
            outputs = pool.map(read_case, [(str(args.directory), case) for case in cases], chunksize=1)
    else:
        outputs = [read_case((str(args.directory), case)) for case in cases]
    table, details = summary(cases, outputs)
    args.output.write_text(json.dumps({'kind': 'synthetic-philippine-layouts', 'seed': args.seed, 'reports': args.reports, 'totals': table, 'cases': details}, indent=1, default=str), encoding='utf-8')
    for group in ['all'] + KINDS:
        if group in table:
            row = table[group]
            print(f"{group:18s} rows {row['expected']:4d} | ready {row['ready right']:4d} ({100 * row['ready coverage']:.1f}%) wrong {row['ready wrong']} (value {row['ready wrong value']}) extra {row['ready extra']} "
                  f"| + held with right value {100 * row['helped coverage']:.1f}% | first reading {row['first reading right']} | failed {row['failed']} | {row['seconds per report']} s")


if __name__ == '__main__':
    main()

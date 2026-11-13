"""Source-linked lab extraction. No inferred units, reference ranges or clinical flags."""
import re
import csv
from .constants import PANEL_DEFS

PARSER_VERSION = '2.4.0'
EXTRA_PANELS = [
    ('Red Blood Cell (RBC)', ['rbc', 'red blood cell', 'red blood cells']),
    ('Hematocrit (Hct)', ['hematocrit', 'haematocrit', 'hct']),
    ('Mean Corpuscular Volume (MCV)', ['mcv', 'mean corpuscular volume']),
    ('Mean Corpuscular Hemoglobin (MCH)', ['mch', 'mean corpuscular hemoglobin']),
    ('Mean Corpuscular Hemoglobin Concentration (MCHC)', ['mchc', 'mean corpuscular hemoglobin concentration']),
    ('Red Cell Distribution Width (RDW)', ['rdw-cv', 'rdw', 'red cell distribution width']),
    ('Neutrophils', ['neutrophils', 'neutrophil', 'neut']),
    ('Lymphocytes', ['lymphocytes', 'lymphocyte', 'lymph']),
    ('Monocytes', ['monocytes', 'monocyte']),
    ('Eosinophils', ['eosinophils', 'eosinophil']),
    ('Basophils', ['basophils', 'basophil']),
    ('Triglycerides', ['triglycerides', 'triglyceride', 'tg']),
    ('Alanine Aminotransferase (ALT)', ['alt', 'sgpt', 'alanine aminotransferase']),
    ('Aspartate Aminotransferase (AST)', ['ast', 'sgot', 'aspartate aminotransferase']),
    ('Urea', ['urea']), ('Uric Acid', ['uric acid']),
    ('Chloride', ['chloride', 'cl']), ('Calcium', ['calcium']),
    ('Thyroid Stimulating Hormone (TSH)', ['tsh', 'thyroid stimulating hormone']),
    ('Estimated GFR (eGFR)', ['egfr', 'estimated gfr']),
    ('Platelets (PLT)', ['platelet count']), ('Mean Platelet Volume (MPV)', ['mpv', 'mean platelet volume']),
    ('PT Patient', ['pt patient']), ('PT Control', ['pt control']), ('INR', ['pt inr', 'inr']),
    ('Promyelocytes', ['promyelocyte', 'promyelocytes']),
    ('Myelocytes', ['myelocyte', 'myelocytes']),
    ('Metamyelocytes', ['metamyelocyte', 'metamyelocytes']),
    ('Stabs', ['stabs', 'band neutrophils']), ('Blasts', ['blasts']),
    ('Atypical Mononuclear Cells', ['atypical mononuclear cell', 'atypical mononuclear cells']),
]
PANELS = [(p['name'], p['keys']) for p in PANEL_DEFS if p['name'] != 'Fasting Blood Glucose'] + EXTRA_PANELS + [
    ('Glucose', ['glucose', 'blood sugar']), ('Fasting Blood Glucose', ['fasting blood glucose', 'fasting glucose', 'fbg']),
    ('White Blood Cell (WBC)', ['white blood cells', 'leukocytes']),
    ('Hemoglobin A1c (HbA1c)', ['hemoglobin a1c']),
]
ALIASES = sorted(((alias, name) for name, keys in PANELS for alias in keys), key=lambda pair: -len(pair[0]))
NAME_PATTERN = re.compile(r'(?<![\w])(?:' + '|'.join(re.escape(alias) for alias, _ in ALIASES) + r')(?![\w])', re.I)
NAMES = {alias.casefold(): name for alias, name in ALIASES}
NUMBER = r'[+−-]?(?:\d+(?:[.,]\d+)?|\.\d+)'
COMPARATOR = r'(?:[<>]=?|[≤≥])\s*'
RANGE_SEPARATOR = r'[-–—−]'
UNIT = r'(?:mL/min(?:/1\.73m[²2])?|(?:[x×]\s*)?10\s*(?:\^\s*)?(?:12|¹²|[³⁶⁹369])\s*/\s*(?:[uµμ]L|L)|(?:mg|mmol|[uµμ]mol|g|ng|pg|mEq|mIU|IU|U)/(?:dL|L|mL)|(?:K|M)/[uµμ]L|cells?/[uµμ]L|Seconds?\(s\)|seconds?|sec|fL|pg|%)'
VALUE = re.compile(r'^\s*(?P<value>(?:' + COMPARATOR + r')?' + NUMBER + r'|negative|positive|non-reactive|reactive|trace|not detected)(?![\w.]|,\d)', re.I)
UNIT_PATTERN = re.compile(UNIT + r'(?!\w)', re.I)
RANGE = re.compile(r'(?P<range>' + NUMBER + r'\s*' + RANGE_SEPARATOR + r'\s*' + NUMBER + r'|' + COMPARATOR + NUMBER + r'|(?:less than|greater than)\s+' + NUMBER + r')', re.I)
RANGE_TAIL = re.compile(r'^\s*' + RANGE_SEPARATOR + r'\s*\d')
EXTRA_NUMBER = re.compile(r'^[\s|,)]*(?:' + COMPARATOR + r')?' + NUMBER + r'(?![\w.]|,\d)')
REFERENCE_LABEL = r'ref(?:erence)?(?:\s+(?:range|interval))?\b\s*[:=]?\s*'
TRAILING_RANGE = re.compile(r'^(?:' + REFERENCE_LABEL + r'|range\b\s*[:=]?\s*)?[\s|,(:]*' + RANGE.pattern, re.I)
LABELED_RANGE_AFTER_UNKNOWN_UNIT = re.compile(
    r'^[^\d<>≤≥]{1,40}?\s+' + REFERENCE_LABEL + RANGE.pattern,
    re.I,
)


def parse_and_extract_lab_document(text_content):
    if not isinstance(text_content, str): text_content = ''
    if len(text_content) > 200_000: raise ValueError('Document text exceeds 200,000 characters')
    biomarkers, unresolved = [], []
    lines = text_content.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    page, reference_first = 1, False
    for index, original in enumerate(lines):
        line = original.strip()
        page_match = re.fullmatch(r'--- Page (\d+) ---', line)
        if page_match:
            page = int(page_match[1]); reference_first = False; continue
        header_ref = re.search(r'\breference\s+(?:range|interval)\b', line, re.I)
        if header_ref and not NAME_PATTERN.search(line):
            header_result = re.search(r'\b(?:result|value)\b', line, re.I)
            reference_first = not header_result or header_result.start() > header_ref.start()
            continue
        # Quoted CSV fields become table cells while source text remains unchanged.
        if ',' in line:
            try:
                cells = next(csv.reader([line]))
                if len(cells) > 1 and NAME_PATTERN.fullmatch(cells[0].strip()):
                    line = '\t'.join(cells)
            except csv.Error:
                pass
        names = list(NAME_PATTERN.finditer(line))
        # Parenthetical aliases refer to the same observation, not a second row.
        names = [m for i, m in enumerate(names) if not (i and NAMES[m[0].casefold()] == NAMES[names[i-1][0].casefold()] and re.fullmatch(r'\s*\(\s*', line[names[i-1].end():m.start()]))]
        for position, match in enumerate(names):
            end = names[position + 1].start() if position + 1 < len(names) else len(line)
            tail = line[match.end():end]
            source = original.strip()
            prefix_unit = None
            table_reference, table_issues = None, []
            annotation = re.match(r'^\s*\(([^)]*)\)', tail)
            if annotation:
                observed = UNIT_PATTERN.fullmatch(annotation[1].strip())
                prefix_unit = observed[0] if observed else None
                tail = tail[annotation.end():]
            tail = re.sub(r'^\s*[:=|,]\s*', '', tail).lstrip()
            # Reference-before-result tables: never use the lower bound as the result.
            if reference_first:
                leading_range = RANGE.search(tail)
                if leading_range:
                    before_range = tail[:leading_range.start()].strip(' \t|,')
                    after_range = tail[leading_range.end():].strip(' \t|,')
                    possible_value = VALUE.match(after_range)
                    if possible_value and not re.search(r'\d', after_range[possible_value.end():]):
                        table_reference = leading_range['range']
                        if before_range:
                            observed_unit = UNIT_PATTERN.fullmatch(before_range)
                            if observed_unit: prefix_unit = observed_unit[0]
                            else: table_issues.append('Unit text is unclear or unsupported; verify it against the original.')
                        tail = after_range
                    else:
                        unresolved.append({'line':index+1,'page':page,'name':NAMES[match[0].casefold()], 'sourceText':source, 'reason':'Result column unclear or multiple dated result columns; do not guess.'})
                        continue
                else:
                    # A table row without a readable reference/result boundary is
                    # unresolved: never consume an exponent in the unit as a value.
                    known_unit = UNIT_PATTERN.match(tail)
                    single_value = VALUE.fullmatch(tail[known_unit.end():].strip()) if known_unit else None
                    if not single_value:
                        unresolved.append({'line':index+1,'page':page,'name':NAMES[match[0].casefold()], 'sourceText':source, 'reason':'Reference/result columns could not be separated.'})
                        continue
            before = UNIT_PATTERN.match(tail)
            if before:
                prefix_unit = before[0]; tail = tail[before.end():].lstrip()
            value_match = VALUE.match(tail)
            if not value_match and not tail.strip() and len(names) == 1 and index + 1 < len(lines):
                continuation = lines[index + 1].strip()
                if not NAME_PATTERN.search(continuation):
                    tail = continuation; value_match = VALUE.match(tail)
                    if value_match: source += '\n' + continuation
            if not value_match:
                unresolved.append({'line': index + 1, 'page': page, 'name': NAMES[match[0].casefold()], 'sourceText': source}); continue
            raw = value_match['value'].strip()
            remaining = tail[value_match.end():]
            if RANGE_TAIL.match(remaining):
                unresolved.append({'line': index + 1, 'page': page, 'name': NAMES[match[0].casefold()], 'sourceText': source}); continue
            issues = list(table_issues)
            value = raw
            if re.fullmatch(NUMBER, raw):
                if ',' in raw: issues.append('Comma-formatted value: confirm decimal or thousands separator.')
                else: value = float(raw.replace('−', '-'))
            flag = re.match(r'^\s*(?:\(?\s*(high|low|normal|H|L)\s*\)?)(?=\s|$|\|)', remaining, re.I)
            status = {'h':'high','l':'low','high':'high','low':'low','normal':'normal'}.get(flag[1].lower(), 'uninterpreted') if flag else 'uninterpreted'
            if flag: remaining = remaining[flag.end():]
            unit_match = re.match(r'^\s*[|,]?\s*(' + UNIT + r')(?!\w)', remaining, re.I)
            unit = unit_match[1] if unit_match else prefix_unit
            if unit_match: remaining = remaining[unit_match.end():]
            after_flag = re.match(r'^\s*\(?(high|low|normal|H|L)\)?(?=\s|$|\|)', remaining, re.I)
            if after_flag:
                status = {'h':'high','l':'low','high':'high','low':'low','normal':'normal'}[after_flag[1].lower()]
                remaining = remaining[after_flag.end():]
            range_source = remaining.lstrip(' \t|,(:')
            range_match = TRAILING_RANGE.match(range_source)
            if not range_match and unit is None and table_reference is None:
                # An explicit reference label can identify the range even when
                # the preceding unit text cannot be interpreted safely.
                range_match = LABELED_RANGE_AFTER_UNKNOWN_UNIT.match(range_source)
            reference = table_reference or (range_match['range'] if range_match else None)
            if range_match:
                remaining = range_source[range_match.end():]
                final_flag = re.match(r'^\s*[|,)]?\s*\(?(high|low|normal|H|L)\)?(?=\s|$|\|)', remaining, re.I)
                if final_flag:
                    if status == 'uninterpreted':
                        status = {'h':'high','l':'low','high':'high','low':'low','normal':'normal'}[final_flag[1].lower()]
                    remaining = remaining[final_flag.end():]
            if EXTRA_NUMBER.match(remaining):
                unresolved.append({'line':index+1, 'page':page, 'name':NAMES[match[0].casefold()],
                                   'sourceText':source, 'reason':'Additional number after the result; check the source columns.'})
                continue
            if unit is None: issues.append('Unit not recognized in source; confirm manually.')
            if reference is None: issues.append('Reference interval not recognized in source.')
            biomarkers.append({'name': NAMES[match[0].casefold()], 'value': value, 'unit': unit,
                'referenceRange': reference, 'status': status, 'sourceText': source,
                'sourceLine': index + 1, 'sourcePage': page, 'reviewIssues': issues})
    counts = {}
    for row in biomarkers: counts[row['name']] = counts.get(row['name'], 0) + 1
    for row in biomarkers:
        if counts[row['name']] > 1: row['reviewIssues'].append('Repeated analyte: confirm specimen/date; observations were not merged.')
    warnings = []
    if not biomarkers: warnings.append('No results recognized. Check image orientation and clarity, or correct/paste the source text.')
    if unresolved: warnings.append('Some recognized test labels have no safely readable result; review unresolved lines.')
    return {'parserVersion': PARSER_VERSION, 'biomarkers': biomarkers, 'detectedCount': len(biomarkers),
        'unresolvedLines': unresolved[:50], 'warnings': warnings,
        'summary': f'{len(biomarkers)} observations extracted for review.' if biomarkers else 'No readable lab observations found.'}

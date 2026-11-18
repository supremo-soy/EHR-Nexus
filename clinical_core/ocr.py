"""Source-linked lab extraction. No inferred units, reference ranges or clinical flags."""
import re
import csv
from .constants import PANEL_DEFS
from .lab_specimens import (SEROLOGY_PANELS, SECTION_ALIASES, SPECIMEN_NAMES, QUALITATIVE, ALWAYS_REVIEW,
                            MICROSCOPY_UNITS, DIFFERENTIAL, section_heading, resolve as resolve_name,
                            conversion_agrees, dated_columns)

PARSER_VERSION = '2.8.0'
AGREEMENT_VERSION = '1.1.0'
# Canonical spelling for units OCR commonly reads with the wrong letter case
# (for example "Pg" for picograms). Only exact case-insensitive matches change.
KNOWN_UNIT_SPELLINGS = ('g/dL', 'g/L', 'mg/dL', 'mg/L', 'mmol/L', 'umol/L', 'mEq/L', 'U/L', 'IU/L', 'mIU/L',
                        'ng/mL', 'pg/mL', 'ng/dL', 'pg', 'fL', '%', 'K/uL', 'M/uL', 'x10^9/L', 'x10^12/L',
                        'mL/min/1.73m2', 'seconds', 'sec', 'L/L', '/hpf', '/lpf')
def unit_key(unit):
    """Comparison key: ignores spacing, letter case and micro-sign variants."""
    if not isinstance(unit, str):
        return None
    return re.sub(r'\s+', '', unit).replace('µ', 'u').replace('μ', 'u').casefold()


_UNIT_KEYS = {unit_key(unit): unit for unit in KNOWN_UNIT_SPELLINGS}


def is_known_unit(unit):
    return unit_key(unit) in _UNIT_KEYS


def canonical_unit(unit):
    """Fix letter case only; printed spacing (for example "x 10^12/L") is kept."""
    if not isinstance(unit, str) or re.search(r'\s', unit):
        return unit
    return _UNIT_KEYS.get(unit_key(unit), unit)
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
] + SEROLOGY_PANELS
PANELS = [(p['name'], p['keys']) for p in PANEL_DEFS if p['name'] != 'Fasting Blood Glucose'] + EXTRA_PANELS + [
    ('Glucose', ['glucose', 'blood sugar']), ('Fasting Blood Glucose', ['fasting blood glucose', 'fasting glucose', 'fbg']),
    ('White Blood Cell (WBC)', ['white blood cells', 'leukocytes', 'wbc count', 'wbccount', 'white blood cell count', 'leukocyte count', 'total wbc']),
    ('Red Blood Cell (RBC)', ['rbc count', 'rbccount', 'red blood cell count', 'red cell count']),
    ('Hemoglobin A1c (HbA1c)', ['hemoglobin a1c']),
]
ALIASES = sorted(((alias, name) for name, keys in PANELS for alias in keys), key=lambda pair: -len(pair[0]))
NAME_PATTERN = re.compile(r'(?<![\w])(?:' + '|'.join(re.escape(alias) for alias, _ in ALIASES) + r')(?![\w])', re.I)
NAMES = {alias.casefold(): name for alias, name in ALIASES}
# Every alias the reader looks for, including urine/stool names resolved by section heading.
ANY_NAME_PATTERN = re.compile(r'(?<![\w])(?:' + '|'.join(re.escape(alias) for alias in sorted(set(NAMES) | SECTION_ALIASES, key=len, reverse=True))
                              + r')(?![\w])', re.I)
LAB_NAMES = set(NAMES.values()) | SPECIMEN_NAMES
NUMBER = r'[+−-]?(?:\d+(?:[.,]\d+)?|\.\d+)'
COMPARATOR = r'(?:[<>]=?|[≤≥])\s*'
RANGE_SEPARATOR = r'[-–—−]'
UNIT = r'(?:L/L|/\s*[hl]pf|mL/min(?:/1\.73m[²2])?|(?:[x×]\s*)?10\s*(?:\^\s*)?(?:12|¹²|[³⁶⁹369])\s*/\s*(?:[uµμ]L|L)|(?:mg|mmol|[uµμ]mol|g|ng|pg|mEq|mIU|IU|U)/(?:dL|L|mL)|(?:K|M)/[uµμ]L|cells?/[uµμ]L|Seconds?\(s\)|seconds?|sec|fL|pg|%)'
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

DUAL = re.compile(r'^[\s|,]*(' + NUMBER + r')\s*(?:\(?(?:high|low|H|L)\)?\s*)?(' + UNIT + r')(?!\w)', re.I)
# Words printed between a test name and its result ("HIV 1/2 Screening: Non-reactive").
_FILLER = re.compile(r'^(?:(?:screening|screen|rapid\s+test|test|antigen|antibody|titer|titre|typing|'
                     r'\((?:ict|elisa|rapid|rdt|cmia|eclia|lfa)[^)]*\))\s*[:=|,]?\s*)+', re.I)
_FLAG = re.compile(r'^\s*\(?(?:high|low|H|L)\)?(?=\s|$|\|)', re.I)


def _qualitative(spec, tail, reference_first):
    """Read a result from a closed vocabulary: {'value', 'unit', 'reference', 'problem'} or None."""
    rest = _FILLER.sub('', tail.lstrip(' \t|,:'))
    first = spec.read(rest)
    if not first:
        return None
    value, used = first
    rest = rest[used:]
    units = []
    def take_unit(text):
        found = re.match(r'^\s*[|,]?\s*(' + UNIT + r')(?!\w)', text, re.I)
        if found:
            units.append(found[1])
            return text[found.end():]
        return text
    rest = take_unit(rest).lstrip(' \t|,:')
    label = re.match(r'^(?:' + REFERENCE_LABEL + r'|range\b\s*[:=]?\s*|normal\b\s*[:=]?\s*)', rest, re.I)
    if label:
        rest = rest[label.end():]
    reference = None
    printed = re.match(r'^\(?\s*' + RANGE.pattern + r'\s*\)?', rest, re.I)
    if printed:
        reference = ' '.join(printed['range'].split()).replace(' - ', '-')
        rest = rest[printed.end():]
    else:
        other = spec.read(rest)
        if other:
            reference = other[0]
            rest = rest[other[1]:]
    rest = take_unit(rest)
    if len({unit_key(u) for u in units}) > 1:
        return {'problem': 'Two different units printed for one result.'}
    if reference is not None and reference_first:
        # Header says the reference column comes first: the second item is the result.
        value, reference = (float(reference) if spec.numeric and re.fullmatch(NUMBER, str(reference)) else reference), value
    if re.search(r'\d', rest):
        return {'problem': 'Additional number after the result; check the source columns.'}
    issues = ['Extra wording after the result is unclear; check the original.'] if re.search(r'[A-Za-z]', rest) else []
    return {'value': value, 'unit': units[0] if units else None,
            'reference': reference if reference is None or isinstance(reference, str) else str(reference), 'problem': None,
            'issues': issues}


def _latest_column(tail, count, latest):
    """Text of the latest dated result column followed by the rest of the row, or None if unclear."""
    if latest is None:
        return None
    values, rest, unit = [], tail, None
    for _ in range(count):
        rest = rest.lstrip(' \t|,')
        value = VALUE.match(rest)
        if not value:
            return None
        rest = rest[value.end():]
        if RANGE_TAIL.match(rest):
            return None
        flag = _FLAG.match(rest)
        if flag:
            rest = rest[flag.end():]
        unit_match = re.match(r'^\s*(' + UNIT + r')(?!\w)', rest, re.I)
        if unit_match:
            if unit and unit_key(unit) != unit_key(unit_match[1]):
                return None
            unit, rest = unit_match[1], rest[unit_match.end():]
        values.append((value['value'].strip(), flag[0].strip() if flag else ''))
    after = rest.lstrip(' \t|,(')
    if EXTRA_NUMBER.match(rest) and not RANGE.match(after):
        return None
    chosen, flag = values[latest]
    return ' '.join(part for part in (chosen, flag, unit or '', rest.strip()) if part)


def parse_and_extract_lab_document(text_content):
    if not isinstance(text_content, str): text_content = ''
    if len(text_content) > 200_000: raise ValueError('Document text exceeds 200,000 characters')
    biomarkers, unresolved = [], []
    lines = text_content.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    page, reference_first, section, columns = 1, False, None, None
    for index, original in enumerate(lines):
        line = original.strip()
        page_match = re.fullmatch(r'--- Page (\d+) ---', line)
        if page_match:
            page = int(page_match[1]); reference_first, section, columns = False, None, None; continue
        heading = section_heading(line)
        if heading:
            section, columns = heading, None
            if not any(resolve_name(m[0], section, NAMES) != (None, None) for m in ANY_NAME_PATTERN.finditer(line)):
                continue
        header_ref = re.search(r'\breference\s+(?:range|interval)\b', line, re.I)
        dated = None if NAME_PATTERN.search(line) else dated_columns(line)
        if (header_ref or dated) and not NAME_PATTERN.search(line):
            columns = dated
            if header_ref and dated:
                # Dated result columns: the reference column comes first only if printed before them.
                reference_first = header_ref.start() < dated[2]
            elif header_ref:
                header_result = re.search(r'\b(?:result|value)\b', line, re.I)
                reference_first = not header_result or header_result.start() > header_ref.start()
            continue
        # Quoted CSV fields become table cells while source text remains unchanged.
        if ',' in line:
            try:
                cells = next(csv.reader([line]))
                if len(cells) > 1 and ANY_NAME_PATTERN.fullmatch(cells[0].strip()):
                    line = '\t'.join(cells)
            except csv.Error:
                pass
        found = []
        for m in ANY_NAME_PATTERN.finditer(line):
            canonical, hold_reason = resolve_name(m[0], section, NAMES)
            if canonical is None and hold_reason is None:
                continue
            if found and canonical is not None and canonical == found[-1][1] and (
                    re.fullmatch(r'\s*\(\s*', line[found[-1][0].end():m.start()]) or canonical in QUALITATIVE):
                # Parenthetical aliases, and words of a text result (for example
                # "Ova/Parasites: no ova seen"), refer to the same observation.
                continue
            found.append((m, canonical, hold_reason))
        names = [m for m, _, _ in found]
        for position, (match, canonical, hold_reason) in enumerate(found):
            end = names[position + 1].start() if position + 1 < len(names) else len(line)
            if hold_reason:
                unresolved.append({'line': index + 1, 'page': page, 'name': canonical or match[0], 'sourceText': original.strip(), 'reason': hold_reason})
                continue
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
            # A garbled remainder of the test name ("RDW-.CV 15.4"): punctuation plus 1-3 letters, then a number.
            tail = re.sub(r'^[-.]{1,2}[A-Za-z]{1,3}\s+(?=[<>≤≥]?\s*\d)', '', tail)
            spec = QUALITATIVE.get(canonical)
            if spec:
                qualitative = _qualitative(spec, tail, reference_first)
                if qualitative is None and not tail.strip() and len(names) == 1 and index + 1 < len(lines):
                    continuation = lines[index + 1].strip()
                    if not ANY_NAME_PATTERN.search(continuation):
                        qualitative = _qualitative(spec, continuation, reference_first)
                        if qualitative: source += '\n' + continuation
                if qualitative is None and tail.strip() and not spec.numeric and not re.match(r'^\s*[<>≤≥]?\s*\d', tail):
                    # Wording outside the expected list (for example a parasite name) is kept for the clinician.
                    qualitative = {'value': ' '.join(tail.split())[:80], 'unit': None, 'reference': None, 'problem': None,
                                   'issues': ['Result wording is not in the expected list; check the original.']}
                if qualitative:
                    if qualitative['problem']:
                        unresolved.append({'line': index + 1, 'page': page, 'name': canonical, 'sourceText': source, 'reason': qualitative['problem']})
                        continue
                    biomarkers.append({'name': canonical, 'value': qualitative['value'], 'unit': canonical_unit(qualitative['unit']),
                        'referenceRange': qualitative['reference'], 'status': 'uninterpreted', 'sourceText': source,
                        'sourceLine': index + 1, 'sourcePage': page, 'reviewIssues': qualitative.get('issues', [])})
                    continue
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
                        unresolved.append({'line':index+1,'page':page,'name':canonical, 'sourceText':source, 'reason':'Result column unclear or multiple dated result columns; do not guess.'})
                        continue
                else:
                    # A table row without a readable reference/result boundary is
                    # unresolved: never consume an exponent in the unit as a value.
                    known_unit = UNIT_PATTERN.match(tail)
                    single_value = VALUE.fullmatch(tail[known_unit.end():].strip()) if known_unit else None
                    if not single_value:
                        unresolved.append({'line':index+1,'page':page,'name':canonical, 'sourceText':source, 'reason':'Reference/result columns could not be separated.'})
                        continue
            before = UNIT_PATTERN.match(tail)
            if before:
                prefix_unit = before[0]; tail = tail[before.end():].lstrip()
            if columns and not reference_first:
                picked = _latest_column(tail, *columns[:2])
                if picked is None:
                    unresolved.append({'line': index + 1, 'page': page, 'name': canonical, 'sourceText': source,
                                       'reason': 'Results for several report dates; the latest column could not be identified safely.'})
                    continue
                tail = picked
            # Some reports print the H/L flag column before the result ("Hemoglobin  L  9.8  g/dL").
            leading = re.match(r'^\(?\s*(high|low|H|L)\s*\)?\s+(?=[<>≤≥]?\s*[+−-]?(?:\d|\.\d))', tail, re.I)
            leading_status = None
            if leading:
                leading_status = 'high' if leading[1].lower().startswith('h') else 'low'
                tail = tail[leading.end():]
            value_match = VALUE.match(tail)
            if not value_match and not tail.strip() and len(names) == 1 and index + 1 < len(lines):
                continuation = lines[index + 1].strip()
                if not NAME_PATTERN.search(continuation):
                    tail = continuation; value_match = VALUE.match(tail)
                    if value_match: source += '\n' + continuation
            if not value_match:
                unresolved.append({'line': index + 1, 'page': page, 'name': canonical, 'sourceText': source}); continue
            raw = value_match['value'].strip()
            remaining = tail[value_match.end():]
            if RANGE_TAIL.match(remaining):
                unresolved.append({'line': index + 1, 'page': page, 'name': canonical, 'sourceText': source}); continue
            issues = list(table_issues)
            value = raw
            if re.fullmatch(NUMBER, raw):
                if ',' in raw: issues.append('Comma-formatted value: confirm decimal or thousands separator.')
                else: value = float(raw.replace('−', '-'))
            flag = re.match(r'^\s*(?:\(?\s*(high|low|normal|H|L)\s*\)?)(?=\s|$|\|)', remaining, re.I)
            status = {'h':'high','l':'low','high':'high','low':'low','normal':'normal'}.get(flag[1].lower(), 'uninterpreted') if flag else 'uninterpreted'
            if flag: remaining = remaining[flag.end():]
            if leading_status:
                if status in ('uninterpreted', leading_status):
                    status = leading_status
                else:
                    issues.append('High/low flags printed before and after the result are unclear.')
            unit_match = re.match(r'^\s*[|,]?\s*(' + UNIT + r')(?!\w)', remaining, re.I)
            unit = canonical_unit(unit_match[1] if unit_match else prefix_unit)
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
            dual = DUAL.match(remaining)
            if dual and unit is not None and isinstance(value, float):
                second, second_unit = float(dual[1]), dual[2]
                rest = remaining[dual.end():].lstrip(' \t|,(:')
                second_range = TRAILING_RANGE.match(rest)
                if second_range:
                    rest = rest[second_range.end():]
                remaining = re.sub(r'^\s*[|,)]?\s*\(?(?:high|low|normal|H|L)\)?(?=\s|$|\|)', '', rest, flags=re.I)
                agrees = unit_key(unit) != unit_key(second_unit) and conversion_agrees(canonical, value, unit, second, second_unit, unit_key)
                if not agrees:
                    issues.append('Second result in another unit is unclear: it could not be confirmed as the same measurement.')
            if unit is not None and unit_key(unit) in MICROSCOPY_UNITS and canonical not in SPECIMEN_NAMES:
                unresolved.append({'line': index + 1, 'page': page, 'name': canonical, 'sourceText': source,
                                   'reason': 'Microscopy unit on a blood test; check which specimen this result is from.'})
                continue
            if EXTRA_NUMBER.match(remaining):
                unresolved.append({'line':index+1, 'page':page, 'name':canonical,
                                   'sourceText':source, 'reason':'Additional number after the result; check the source columns.'})
                continue
            if unit is None: issues.append('Unit not recognized in source; confirm manually.')
            if reference is None: issues.append('Reference interval not recognized in source.')
            biomarkers.append({'name': canonical, 'value': value, 'unit': unit,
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


# --- Automatic acceptance -------------------------------------------------
# A row enters the chart without manual review only when every field is
# present and consistent. Image pages need two independent OCR readings that
# agree on the value; anything uncertain is held back, never guessed.
_ACCEPTED_TEXT_VALUES = {'negative', 'positive', 'non-reactive', 'reactive', 'trace', 'not detected'}
_BLOCKING_ISSUE = re.compile(r'comma-formatted|unclear|repeated analyte|not in the expected list', re.I)
_SIMPLE_RANGE = re.compile(r'^\s*(' + NUMBER + r')\s*' + RANGE_SEPARATOR + r'\s*(' + NUMBER + r')\s*$')


def _number(value):
    try:
        return float(str(value).replace('−', '-').replace(',', ''))
    except (TypeError, ValueError):
        return None


def _same_value(a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        from decimal import Decimal
        return Decimal(str(a)) == Decimal(str(b))
    return isinstance(a, str) and isinstance(b, str) and ' '.join(a.split()).casefold() == ' '.join(b.split()).casefold()


def _range_key(text):
    return re.sub(r'\s+', '', str(text)).replace('–', '-').replace('—', '-').replace('−', '-').casefold()


def _final_check(row):
    """Return a reason this row must be held back, or None if it can be accepted."""
    value = row.get('value')
    name = row.get('name')
    if name in ALWAYS_REVIEW:
        return ALWAYS_REVIEW[name]
    spec = QUALITATIVE.get(name)
    if spec and (isinstance(value, str) or spec.numeric):
        # Closed vocabularies (and plausible urine pH/specific gravity) replace the reference-range checks.
        if not spec.accept(value):
            return 'Result text needs the original report.' if isinstance(value, str) else 'Value is outside the possible range; check the original.'
        if row.get('unit') is not None and not is_known_unit(row['unit']):
            return 'Unit was not recognized.'
        if any(_BLOCKING_ISSUE.search(issue) for issue in row.get('reviewIssues') or []):
            return 'The source row is ambiguous.'
        return None
    if isinstance(value, str) and value.casefold() not in _ACCEPTED_TEXT_VALUES:
        return 'Result text needs the original report.'
    fraction_bounds = _SIMPLE_RANGE.match(str(row.get('referenceRange') or ''))
    # CBC differential printed as a fraction of 1 with no unit, consistent with its printed range.
    fraction = (name in DIFFERENTIAL and isinstance(value, (int, float)) and 0 <= value <= 1 and fraction_bounds is not None
                and 0 <= (_number(fraction_bounds[1]) or -1) <= (_number(fraction_bounds[2]) or 9) <= 1)
    if row.get('unit') is None and not isinstance(value, str) and not fraction:
        return 'Unit was not read clearly.'
    if row.get('unit') is not None and not is_known_unit(row['unit']):
        return 'Unit was not recognized.'
    if row.get('referenceRange') is None:
        return 'Reference range was not read clearly.'
    if any(_BLOCKING_ISSUE.search(issue) for issue in row.get('reviewIssues') or []):
        return 'The source row is ambiguous.'
    bounds = _SIMPLE_RANGE.match(str(row['referenceRange']))
    number = value if isinstance(value, (int, float)) else None
    if bounds and number is not None:
        low, high = _number(bounds[1]), _number(bounds[2])
        if low is None or high is None or low > high:
            return 'Reference range was not read clearly.'
        # A dropped or added decimal point lands far outside the range; extreme
        # values are also the ones that most need a person to see the original.
        if (high > 0 and number > high * 4) or (low > 0 and number < low / 4):
            return 'Value is far outside the reference range; possible decimal error.'
        status = row.get('status')
        if (status == 'high' and number <= high) or (status == 'low' and number >= low):
            return 'The printed high/low flag does not match the value.'
    return None


def accept_single_reading(parsed):
    """Text-layer PDF pages: the text is exact, so only completeness checks apply."""
    accepted, held = [], []
    for row in parsed.get('biomarkers', []):
        reason = _final_check(row)
        if reason:
            held.append({'name': row['name'], 'page': row.get('sourcePage', 1), 'line': row.get('sourceLine'),
                         'sourceText': row.get('sourceText'), 'reason': reason})
        else:
            accepted.append({**row, 'acceptance': 'text-layer'})
    return accepted, held


def _engine_agreed(pairs, key):
    """Agreed value from (engine, value) pairs, counting engines rather than readings.

    One distinct value: it. Several: the only value read by two different engines;
    otherwise a conflict. Extra readings from one engine can never outvote the other engine.
    """
    candidates = {}
    for engine, value in pairs:
        if value is not None:
            candidates.setdefault(key(value), [value, set()])[1].add(engine)
    if not candidates:
        return None, False
    if len(candidates) == 1:
        return next(iter(candidates.values()))[0], False
    strong = [value for value, found in candidates.values() if len(found) >= 2]
    return (strong[0], False) if len(strong) == 1 else (None, True)


def _digits(value):
    from decimal import Decimal
    text = format(Decimal(str(value)).normalize(), 'f')
    return text.replace('.', '').replace('-', '').lstrip('0') or '0'


def _window(reference):
    """Plausible values for a printed range: within 4x of its bounds (same rule as the final check)."""
    bounds = _SIMPLE_RANGE.match(str(reference or ''))
    if not bounds:
        return None
    low, high = _number(bounds[1]), _number(bounds[2])
    if low is None or high is None or low > high:
        return None
    return (low / 4 if low > 0 else float('-inf')), high * 4


def _resolve_decimal_dropout(pairs):
    """Keep the readings two engines agree on when every other reading differs only by a lost or moved
    decimal point and is impossible against the printed range (for example 98 vs 9.8 g/dL, range 14-17).

    Returns the agreeing (engine, row) pairs, or None when the disagreement is anything else.
    """
    groups = {}
    for engine, row in pairs:
        value = row.get('value')
        if not isinstance(value, (int, float)):
            return None
        groups.setdefault(_digits(value) + '|' + format(value, 'g'), []).append((engine, row))
    strong = [group for group in groups.values() if len({engine for engine, _ in group}) >= 2]
    if len(strong) != 1:
        return None
    agreed = strong[0]
    value = agreed[0][1]['value']
    windows = {_window(row.get('referenceRange')) for _, row in agreed if row.get('referenceRange')} - {None}
    if len(windows) != 1:
        return None
    low, high = windows.pop()
    if not low <= value <= high:
        return None
    for group in groups.values():
        if group is agreed:
            continue
        other = group[0][1]['value']
        if _digits(other) != _digits(value) or low <= other <= high:
            return None
    return agreed


def _resolve_range_dropout(pairs, value):
    """Printed range when readings differ only by lost decimal points and exactly one version fits the
    agreed result (for example 4.5-11.0 vs 45-110 for a WBC of 6.78)."""
    if not isinstance(value, (int, float)):
        return None
    ranges = {_range_key(row['referenceRange']): row['referenceRange'] for _, row in pairs if row.get('referenceRange')}
    if len({re.sub(r'\D', '', key).lstrip('0') for key in ranges}) != 1:
        return None
    fitting = [text for text in ranges.values() if (_window(text) and _window(text)[0] <= value <= _window(text)[1])]
    return fitting[0] if len(fitting) == 1 else None


def accept_readings(readings, engines=None):
    """Image pages: keep rows where readings from two different engines agree and none disagrees.

    Each reading is a parse result from an OCR engine on some preparation of
    the page; `engines` names the engine of each reading (default: all
    different). Two readings from the same engine can repeat the same misread,
    so agreement must span at least two engines. A reading that missed the row
    does not block it; a reading that found a different value does.
    """
    engines = list(engines) if engines is not None else list(range(len(readings)))
    groups = []
    for parsed in readings:
        grouped = {}
        for row in parsed.get('biomarkers', []):
            grouped.setdefault((row.get('sourcePage', 1), row['name']), []).append(row)
        groups.append(grouped)
    keys = set().union(*groups) if groups else set()
    def first_line(key):
        return min(r.get('sourceLine') or 0 for g in groups for r in g.get(key, []))
    accepted, held = [], []
    for key in sorted(keys, key=lambda k: (k[0], first_line(k))):
        page, name = key
        found = [g[key] for g in groups if key in g]
        found_engines = {engines[i] for i, g in enumerate(groups) if key in g}
        anchor = found[0][0]
        def hold(reason):
            # What each reading saw, so a clinician can choose instead of retyping (for example 15.4 or 154).
            seen = []
            for rows_found in found:
                row = rows_found[0]
                option = {'value': row.get('value'), 'unit': row.get('unit'), 'referenceRange': row.get('referenceRange')}
                if option['value'] is not None and option not in seen:
                    seen.append(option)
            held.append({'name': name, 'page': page, 'line': anchor.get('sourceLine'),
                         'sourceText': anchor.get('sourceText'), 'reason': reason, 'readings': seen[:4]})
        if any(len(rows) > 1 for rows in found):
            hold('This test appears more than once on the page.'); continue
        rows = [r[0] for r in found]
        pairs = [(engines[i], g[key][0]) for i, g in enumerate(groups) if key in g]
        if len(rows) < 2 or len(found_engines) < 2:
            hold('Only one reading found this row.' if len(rows) < 2 else 'Only one OCR engine found this row.'); continue
        if any(not _same_value(rows[0]['value'], r['value']) for r in rows[1:]):
            pairs = _resolve_decimal_dropout(pairs)
            if pairs is None:
                hold('The readings disagree on the value.'); continue
            rows = [row for _, row in pairs]
        merged = dict(rows[0])
        known_units = [(e, r['unit']) for e, r in pairs if r.get('unit') is not None and is_known_unit(r['unit'])]
        unit, unit_conflict = _engine_agreed(known_units or [(e, r.get('unit')) for e, r in pairs], unit_key)
        if unit_conflict:
            hold('The readings disagree on the unit.'); continue
        merged['unit'] = canonical_unit(unit) if unit is not None and not re.search(r'\s', unit) else unit
        reference, range_conflict = _engine_agreed([(e, r.get('referenceRange')) for e, r in pairs], _range_key)
        if range_conflict:
            reference = _resolve_range_dropout(pairs, merged['value'])
            if reference is None:
                hold('The readings disagree on the reference range.'); continue
        merged['referenceRange'] = reference
        flag, flag_conflict = _engine_agreed([(e, r.get('status')) for e, r in pairs if r.get('status') not in ('uninterpreted', None)],
                                             lambda v: v)
        if flag_conflict:
            hold('The readings disagree on the high/low flag.'); continue
        merged['status'] = flag or 'uninterpreted'
        merged['reviewIssues'] = [issue for r in rows for issue in (r.get('reviewIssues') or [])
                                  if _BLOCKING_ISSUE.search(issue)]
        reason = _final_check(merged)
        if reason:
            hold(reason); continue
        merged['reviewIssues'] = []
        merged['agreeingReadings'] = len(rows)
        accepted.append({**merged, 'acceptance': 'reading-agreement'})
    return accepted, held


def accept_agreeing_readings(primary, secondary):
    """Two-reading form of accept_readings."""
    return accept_readings([primary, secondary])

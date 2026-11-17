"""Check automatic lab reading on real (de-identified) reports.

Step 1 - read the reports and create a check sheet:
    backend-api/venv/Scripts/python.exe security-tests/quality/ocr_real_report_check.py read FOLDER

  Reads every PDF/JPG/PNG in FOLDER with the same code the worker uses and
  writes FOLDER/check-sheet.csv. Each row is one value the system would enter
  automatically, or one row it held back.

Step 2 - open check-sheet.csv in Excel. For every "auto-entered" row, compare
  the value, unit and range with the paper report and type Y (all correct) or
  N (anything wrong) in the "correct" column. If the report has results the
  sheet does not list at all, add the count in "missed_rows" on any row of
  that file. Save as CSV.

Step 3 - score it:
    backend-api/venv/Scripts/python.exe security-tests/quality/ocr_real_report_check.py score FOLDER

Keep the folder outside the repository (for example D:/EHR-Nexus-Private/ocr-check).
Use reports with names and IDs blacked out; the printed-name check is not run here.
Nothing is uploaded or stored in the database.
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend-api'), str(ROOT)]
SHEET = 'check-sheet.csv'
COLUMNS = ['file', 'status', 'test', 'value', 'unit', 'reference_range', 'flag', 'held_reason', 'source_line',
           'correct', 'missed_rows']
TYPES = {'.pdf', '.jpg', '.jpeg', '.png'}


def read(folder):
    import os
    from services.document_processing import read_saved_document
    from services.malware_scanner import scan
    files = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in TYPES)
    if not files:
        raise SystemExit(f'No PDF, JPG or PNG files in {folder}')
    os.environ['UPLOAD_FOLDER'] = str(folder.resolve())
    rows = []
    for number, path in enumerate(files, 1):
        print(f'[{number}/{len(files)}] {path.name}', flush=True)
        if scan(path).get('verdict') != 'clean':
            rows.append({'file': path.name, 'status': 'not-read', 'held_reason': 'Security scan did not clear the file'})
            continue
        try:
            result = read_saved_document(path.name, cleared_source=path.read_bytes())
        except Exception as error:  # report and continue with the next file
            rows.append({'file': path.name, 'status': 'not-read', 'held_reason': f'Could not read: {type(error).__name__}'})
            continue
        acceptance = result.get('automaticAcceptance') or {}
        accepted = acceptance.get('rows') if acceptance.get('eligible') else []
        for row in accepted or []:
            rows.append({'file': path.name, 'status': 'auto-entered', 'test': row['name'], 'value': row['value'],
                         'unit': row.get('unit'), 'reference_range': row.get('referenceRange'),
                         'flag': row.get('status'), 'source_line': row.get('sourceText')})
        for row in acceptance.get('heldBack') or []:
            rows.append({'file': path.name, 'status': 'held-back', 'test': row.get('name'),
                         'held_reason': row.get('reason'), 'source_line': row.get('sourceText')})
        if not accepted and not acceptance.get('heldBack'):
            rows.append({'file': path.name, 'status': 'nothing-read', 'held_reason': 'No results recognized'})
    target = folder / SHEET
    with target.open('w', newline='', encoding='utf-8-sig') as stream:
        writer = csv.DictWriter(stream, COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    entered = sum(r['status'] == 'auto-entered' for r in rows)
    print(f'\nWrote {target}\n{entered} values entered automatically, '
          f'{sum(r["status"] == "held-back" for r in rows)} held back, across {len(files)} files.')


def score(folder):
    with (folder / SHEET).open(encoding='utf-8-sig') as stream:
        rows = list(csv.DictReader(stream))
    entered = [r for r in rows if r['status'] == 'auto-entered']
    marks = [r['correct'].strip().upper()[:1] for r in entered]
    unmarked = marks.count('')
    correct, wrong = marks.count('Y'), marks.count('N')
    held = sum(r['status'] == 'held-back' for r in rows)
    missed = sum(int(r['missed_rows']) for r in rows if (r.get('missed_rows') or '').strip().isdigit())
    total = correct + wrong + held + missed
    print(f'Files: {len({r["file"] for r in rows})}')
    print(f'Values entered automatically: {len(entered)} (checked {correct + wrong}, not yet marked {unmarked})')
    if correct + wrong:
        print(f'  Correct: {correct}   Wrong: {wrong}   Accuracy: {correct / (correct + wrong):.1%}')
    if total:
        print(f'Rows entered automatically out of all rows on the reports: {correct / total:.1%}'
              f' (held back {held}, missed entirely {missed})')
    for r in entered:
        if r['correct'].strip().upper().startswith('N'):
            print(f'  WRONG  {r["file"]}: {r["test"]} = {r["value"]} {r["unit"]} ({r["reference_range"]})')


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] not in ('read', 'score'):
        print(__doc__)
        raise SystemExit(2)
    folder = Path(sys.argv[2])
    if not folder.is_dir():
        raise SystemExit(f'Folder not found: {folder}')
    (read if sys.argv[1] == 'read' else score)(folder)

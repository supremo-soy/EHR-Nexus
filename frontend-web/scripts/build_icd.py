"""Run with a folder containing both WHO 2026-01 downloads as the argument."""
import io
import json
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

BASE = 'https://icdcdn.who.int/static/releasefiles/2026-01/'
MMS = 'SimpleTabulation-ICD-11-MMS-en'


def rows(archive, name):
    with ZipFile(Path(sys.argv[1]) / (archive + '.zip')) as source:
        workbook = source.read(name + '.xlsx')
    with ZipFile(io.BytesIO(workbook)) as book:
        strings = [''.join(node.itertext()) for node in ET.fromstring(book.read('xl/sharedStrings.xml'))]
        with book.open('xl/worksheets/sheet1.xml') as sheet:
            for _, row in ET.iterparse(sheet):
                if not row.tag.endswith('}row'):
                    continue
                values = {}
                for cell in row:
                    value = cell.findtext('{*}v', '')
                    values[cell.get('r')[0]] = strings[int(value)] if cell.get('t') == 's' else value
                yield values
                row.clear()


def build():
    ten, eleven = {}, {}
    for r in rows(MMS, MMS):
        if r.get('F') == 'category' and r.get('C') and r.get('I') != 'X':
            eleven[r['C']] = [re.sub(r'^(?:-\s+)+', '', r['E']).strip(), '']
    for r in rows('mapping', '10To11MapToOneCategory'):
        if r.get('A') in ('category', 'modifiedcategory') and r.get('C'):
            ten[r['C']] = [r['E'], r.get('J') if r.get('J') in eleven else '']
    for r in rows('mapping', '11To10MapToOneCategory'):
        if r.get('B') in eleven and r.get('E') in ten:
            eleven[r['B']][1] = r['E']
    assert ten['I10'][1] == 'BA00.Z' and eleven['5A11'][1] == 'E11'
    data = {'source': 'World Health Organization, ICD-10 mapping tables and ICD-11 MMS, 2026-01',
            'license': 'https://icd.who.int/docs/icd-api/license/',
            'files': [BASE + MMS + '.zip', BASE + 'mapping.zip'], '10': ten, '11': eleven}
    path = Path(__file__).resolve().parents[1] / 'public/icd/who-2026-01.json'
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(len(ten), len(eleven), eleven['5A11'], ten['I10'])


if __name__ == '__main__':
    build()

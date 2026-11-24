"""Download the third-party source datasets into datasets/sources/ (git-ignored).

    python Ai-System/datasets/fetch_sources.py

Only public, verifiable sources. LOINC, UMLS and MIMIC-IV need personal
registration or credentialing and are deliberately not fetched here.
See SOURCES.md for provenance and licences.
"""
import csv
import hashlib
import html
import json
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent / 'sources'
AGENT = {'User-Agent': 'Mozilla/5.0 (dataset fetch)'}


def download(url, target, md5=None):
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and (md5 is None or hashlib.md5(target.read_bytes()).hexdigest() == md5):
        print('present ', target.relative_to(ROOT))
        return
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=900) as response:
        target.write_bytes(response.read())
    if md5 and hashlib.md5(target.read_bytes()).hexdigest() != md5:
        raise SystemExit(f'Checksum mismatch for {target.name}')
    print('fetched ', target.relative_to(ROOT))


def ddxplus():
    # DDXPlus Dataset (English), figshare article 22687585, CC BY 4.0.
    with urllib.request.urlopen(urllib.request.Request('https://api.figshare.com/v2/articles/22687585', headers=AGENT), timeout=60) as r:
        files = json.load(r)['files']
    for item in files:
        download(item['download_url'], ROOT / 'ddxplus' / item['name'], item.get('computed_md5'))


def columbia():
    # Disease-Symptom Knowledge Database (Columbia DBMI), 2004 NYP discharge summaries.
    page = ROOT / 'columbia' / 'page.html'
    download('https://people.dbmi.columbia.edu/~friedma/Projects/DiseaseSymptomKB/index.html', page)
    text = page.read_text(encoding='latin-1')
    cells = [[' '.join(html.unescape(re.sub(r'<[^>]+>', '', c)).split())
              for c in re.findall(r'<td[^>]*>(.*?)</td>', row, re.S | re.I)]
             for row in re.findall(r'<tr[^>]*>(.*?)</tr>', text, re.S | re.I)][1:]

    def concepts(value):
        found = []
        for part in value.split('^'):
            match = re.match(r'(?:UMLS:)?(C\d+)_(.*)', part.strip())
            found.append((match[1], match[2].strip()) if match else ('', part.strip()))
        return found

    rows, disease, count, rank = [], None, None, 0
    for cell in cells:
        if len(cell) < 3:
            continue
        if cell[0]:
            disease, count, rank = concepts(cell[0]), int(cell[1]) if cell[1].isdigit() else None, 0
        if not cell[2]:
            continue
        rank += 1
        symptom = concepts(cell[2])
        rows.append({'disease_cui': disease[0][0], 'disease': disease[0][1],
                     'disease_synonyms': '|'.join(name for _, name in disease[1:]), 'disease_count': count,
                     'symptom_rank': rank, 'symptom_cui': symptom[0][0], 'symptom': symptom[0][1],
                     'symptom_synonyms': '|'.join(name for _, name in symptom[1:])})
    with (ROOT / 'columbia' / 'columbia_disease_symptom.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print('parsed   columbia_disease_symptom.csv:', len({r['disease'] for r in rows}), 'diseases,', len(rows), 'pairs')


def icd10():
    # WHO ICD-10 2019 (English), ClaML and metadata text files.
    for name in ('claml/icd102019en.xml.zip', 'meta/icd102019enMeta.zip'):
        download('https://icdcdn.who.int/icd10/' + name, ROOT / 'icd10' / Path(name).name)


GUIDELINES = {
    'dengue_cpg_2023_pcp.pdf': 'https://vle.upm.edu.ph/pluginfile.php/247864/mod_resource/content/2/CPG%20Dengue%202023.pdf',
    'philhealth_pc2026-0009_dengue.pdf': 'https://www.philhealth.gov.ph/circulars/2026/PC2026-0009.pdf',
    'hypertension_cpg_2020_exec_summary.pdf': 'https://rcastoragev2.blob.core.windows.net/d562129c11b5cf3af1200692ef9f58c2/PMC8678709.pdf',
    'philhealth_circ2016-003_cap.pdf': 'https://www.philhealth.gov.ph/circulars/2016/circ2016-003.pdf',
    'ntp_mop_2014_5th_ed_philhealth.pdf': 'https://www.philhealth.gov.ph/partners/providers/pdf/NTCP_MoP2014.pdf',
    'philhealth_leptospirosis_policy_statements.pdf': 'https://www.philhealth.gov.ph/partners/providers/pdf/Leptospirosis_Policy_Statements.pdf',
}


def guidelines():
    for name, url in GUIDELINES.items():
        download(url, ROOT / 'ph-guidelines' / name)
    download('https://ihs-headache.org/wp-content/uploads/2020/05/ICHD-3-Pocket-version.pdf', ROOT / 'criteria' / 'ichd3_pocket_version.pdf')


def ddinter():
    # DDInter 2.0 downloadable interaction files. Licence: CC BY-NC-SA 4.0 (non-commercial).
    for code in 'ABDHLPRV':
        download(f'https://ddinter2.scbdd.com/static/media/download/ddinter_downloads_code_{code}.csv',
                 ROOT / 'ddinter' / f'ddinter_downloads_code_{code}.csv')


def pnf():
    # Philippine National Formulary Essential Medicines List (PhilHealth copy), and its ingredient names.
    import re
    pdf = ROOT / 'pnf' / 'pnf_eml_2022-11-02.pdf'
    download('https://www.philhealth.gov.ph/partners/providers/pdf/PNF-EML_11022022.pdf', pdf)
    import fitz
    with fitz.open(pdf) as document:
        lines = [line.strip() for page in document for line in page.get_text().splitlines()]
    route = re.compile(r'^(Oral|Inhalation|Ophthalmic|Parenteral|Topical|Rectal|Vaginal|Nasal|Otic|Sublingual|Transdermal|Buccal|Intravenous|'
                       r'Subcutaneous|Intramuscular|Dental|Cutaneous|Local|Irrigation|Intradermal|Intrathecal|Intravesical|Intra)\b', re.I)
    names, previous = set(), []
    for line in lines:
        if not line:
            continue
        if route.match(line):
            candidates = [x for x in previous[-2:] if not route.match(x) and not re.match(r'^[\d(⊗*]', x)
                          and not re.search(r'\d+\s*(mg|mL|%|g|micrograms|IU|units)', x)]
            if candidates:
                name = re.sub(r'\([^)]*\)', '', candidates[-1]).strip(' ,')
                if 2 < len(name) < 80 and re.match(r'^[A-Z][A-Za-z0-9 ,+\-/]+$', name):
                    names.add(name)
        previous.append(line)
    (ROOT / 'pnf' / 'pnf_ingredients.json').write_text(json.dumps(sorted(names), indent=0), encoding='utf-8')
    print('parsed   pnf_ingredients.json:', len(names), 'ingredients')


def external():
    # Published patient cases for testing the engine from outside the project (see knowledge/external_cases.py).
    files = {
        'avey_vignettes.jsonl': ('https://raw.githubusercontent.com/medaks/medask-benchmarks/master/symptomcheck_bench/vignettes/avey_vignettes.jsonl', 'daf095b2799f1e9012657596a987250d'),
        'semigran_vignettes.jsonl': ('https://raw.githubusercontent.com/medaks/medask-benchmarks/master/triage_bench/vignettes/semigran_vignettes.jsonl', '3e692879bbdb18d84cea3711a8df08e5'),
        'medqa_train.jsonl': ('https://huggingface.co/datasets/GBaker/MedQA-USMLE-4-options/resolve/main/phrases_no_exclude_train.jsonl', '991f14b60ece103d07258753c78c6e08'),
        'medqa_test.jsonl': ('https://huggingface.co/datasets/GBaker/MedQA-USMLE-4-options/resolve/main/phrases_no_exclude_test.jsonl', 'aedd3959d6a3edd2d9f2cc9bdd595e89'),
        'agentclinic_medqa_extended.jsonl': ('https://raw.githubusercontent.com/SamuelSchmidgall/AgentClinic/main/agentclinic_medqa_extended.jsonl', 'db9cc92a7b44baa02461bf466c17bbc5'),
    }
    for name, (url, md5) in files.items():
        download(url, ROOT / 'external' / name, md5)


if __name__ == '__main__':
    ddxplus()
    columbia()
    icd10()
    guidelines()
    ddinter()
    pnf()
    external()

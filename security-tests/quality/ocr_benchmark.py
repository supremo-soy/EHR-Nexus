"""Offline source-to-field benchmark. Synthetic results never approve clinical extraction."""
import argparse,hashlib,json,os,re,sys,time
from datetime import datetime,timezone
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT),str(ROOT/'backend-api')]
from clinical_core.evaluation import interval
from clinical_core.validation import digest,assess_criteria

OBSERVATION_FIELDS = ('name', 'value', 'unit', 'referenceRange')
EXACT_MATCH_TARGET = 0.99

def runtime_identity():
    import importlib.metadata
    from clinical_core.governance import software_identity
    result=software_identity()
    result['benchmarkHash']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    result['documentReaderHash']=hashlib.sha256((ROOT/'backend-api/services/document_processing.py').read_bytes()).hexdigest()
    for name in ('backend-api/services/document_ocr.cjs','frontend-web/src/utils/ocrTextLayout.js'):
        result[name]=hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
    result['documentLibraries']={name:importlib.metadata.version(name) for name in ('PyMuPDF','Pillow','pytesseract')}
    return result

def synthetic_cases():
    row=lambda name,value,unit,ref,page=1:dict(name=name,value=value,unit=unit,referenceRange=ref,page=page)
    w=row('White Blood Cell (WBC)',8.2,'K/uL','4-11')
    h=row('Hemoglobin (Hgb)',150,'g/L','140-165')
    return [
      dict(id='text-pdf',format='pdf',pages=['Patient: Synthetic A\nCollected: 2026-01-01\nWBC 8.2 K/uL ref 4-11'],expected=[w],dates=['2026-01-01']),
      dict(id='decimal',format='pdf',pages=['Synthetic laboratory report\nWBC 0.82 K/uL ref 4-11'],expected=[{**w,'value':.82}]),
      dict(id='unsupported-unit',format='pdf',pages=['Synthetic laboratory report\nWBC 8.2 turtles ref 4-11'],expected=[{**w,'unit':None}]),
      dict(id='unclear-digit',format='pdf',pages=['Synthetic laboratory report\nWBC O.82 K/uL ref 4-11'],expected=[]),
      dict(id='reference-before-result',format='pdf',pages=['TEST NAME UNIT REFERENCE RANGE RESULT\nHemoglobin g/L 140-165 150'],expected=[h]),
      dict(id='multi-patient',format='pdf',pages=['Patient: Synthetic A\nPatient ID: SYN-A\nWBC 8.2 K/uL ref 4-11','Patient: Synthetic B\nPatient ID: SYN-B\nHemoglobin 150 g/L ref 140-165'],expected=[w,{**h,'page':2}],multiplePatients=True),
      dict(id='repeated-analyte-pages',format='pdf',pages=['Patient: Synthetic A\nCollected: 2026-01-01\nWBC 8.2 K/uL ref 4-11','Patient: Synthetic A\nCollected: 2026-02-01\nWBC 7.1 K/uL ref 4-11'],expected=[w,{**w,'value':7.1,'page':2}],dates=['2026-01-01','2026-02-01']),
      *[dict(id=name,format=kind,pages=['Patient: Synthetic A\nSynthetic laboratory report\nWBC 8.2 K/uL ref 4-11'],expected=[w],rotation=rotation,contrast=contrast)
        for name,kind,rotation,contrast in [('photograph','image',0,0),('low-contrast','image',0,160),('rotated-90','image',90,0),('scanned-pdf','scan',0,0)]]]

def render(case,directory):
    import fitz
    from PIL import Image,ImageDraw,ImageFont
    path=directory/(case['id']+('.png' if case['format']=='image' else '.pdf'))
    if case['format']=='pdf':
        with fitz.open() as pdf:
            for text in case['pages']:
                page=pdf.new_page();page.insert_text((40,65),text,fontsize=13)
            pdf.save(path)
    else:
        with Image.new('RGB',(1400,850),'white') as image:
            fonts=['C:/Windows/Fonts/arial.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']
            font=next((ImageFont.truetype(p,34) for p in fonts if Path(p).exists()),ImageFont.load_default())
            ImageDraw.Draw(image).multiline_text((60,70),case['pages'][0],font=font,fill=(case.get('contrast',0),)*3,spacing=30)
            if case['format']=='scan':
                import io
                data=io.BytesIO();image.save(data,format='PNG')
                with fitz.open() as pdf:page=pdf.new_page(width=700,height=425);page.insert_image(page.rect,stream=data.getvalue());pdf.save(path)
            else:
                with image.rotate(case.get('rotation',0),expand=True,fillcolor='white') as rotated:rotated.save(path)
    return path

def canonical(value,field):
    if value is None:return None
    if field == 'name':
        return ' '.join(str(value).split())
    if field=='value':
        from decimal import Decimal,InvalidOperation
        try:
            number = Decimal(str(value))
            if number.is_finite():
                return number
        except InvalidOperation:
            pass
    return re.sub(r'\s+','',str(value)).replace('\u03bc','u').replace('\u00b5','u').replace('\u2013','-')

def source_page(row):
    match = re.match(r'Page ([1-9][0-9]*)\b', row.get('source') or '')
    return int(match.group(1)) if match else None

def observation_key(row, page):
    return (page, *(canonical(row.get(field), field) for field in OBSERVATION_FIELDS))

def exact_observations(expected, observed):
    """Match full rows once each, so duplicate output cannot inflate accuracy."""
    truth = Counter(observation_key(row, row.get('page', 1)) for row in expected)
    output = Counter(observation_key(row, source_page(row)) for row in observed)
    matches = sum((truth & output).values())
    return {
        'expected': len(expected),
        'extracted': len(observed),
        'exactMatches': matches,
        'unmatchedExpected': len(expected) - matches,
        'unmatchedExtracted': len(observed) - matches,
    }

def exact_match_summary(outcomes):
    totals = Counter()
    for outcome in outcomes:
        totals.update(outcome['observationMatch'])
    expected = totals['expected']
    extracted = totals['extracted']
    exact = totals['exactMatches']
    denominator = expected + totals['unmatchedExtracted']
    score = exact / denominator if denominator else None
    complete = sum(case['reportMatchesExactly'] for case in outcomes)
    errors = sum('executionFailed' in case for case in outcomes)
    unsafe_cases = sum(bool(case.get('automaticAssignment') or case.get('silentlyVerified')) for case in outcomes)
    return {
        **dict(totals),
        'exactMatch': score,
        'exactMatchFormula': 'exact matches / (expected rows + unmatched extracted rows)',
        'exactPrecision': exact / extracted if extracted else None,
        'exactRecall': exact / expected if expected else None,
        'completeReports': complete,
        'totalReports': len(outcomes),
        'completeReportRate': complete / len(outcomes) if outcomes else None,
        'executionFailures': errors,
        'unsafeCases': unsafe_cases,
        'target': EXACT_MATCH_TARGET,
        'targetMetOnDataset': score is not None and score >= EXACT_MATCH_TARGET and not errors and not unsafe_cases,
    }

def compare(case,result):
    rows=list(result.get('biomarkers') or []);metrics={k:Counter() for k in (*OBSERVATION_FIELDS,'date')}
    exact = exact_observations(case['expected'], rows)
    failures=[]
    pairs = []
    unmatched = []
    for wanted in case['expected']:
        key = observation_key(wanted, wanted.get('page', 1))
        match = next((row for row in rows if observation_key(row, source_page(row)) == key), None)
        if match is None:
            unmatched.append(wanted)
        else:
            rows.remove(match)
            pairs.append((wanted, match))
    for wanted in unmatched:
        page = wanted.get('page', 1)
        match=next((r for r in rows if r.get('name')==wanted['name'] and source_page(r)==page),None)
        # A unique source row on this page can expose an analyte mislabel, rather than
        # classifying every incorrect name as an unrelated abstention.
        if match is None:
            candidates=[r for r in rows if source_page(r)==page]
            if wanted.get('sourceLine'):
                candidates=[r for r in candidates if re.match(r'Page '+str(page)+r', line '+str(wanted['sourceLine'])+r'\b',r.get('source') or '')]
            elif sum(r.get('page',1)==page for r in case['expected'])!=1:candidates=[]
            if len(candidates)==1:match=candidates[0]
        if match is not None:rows.remove(match)
        pairs.append((wanted, match))
    for wanted, match in pairs:
        for field in OBSERVATION_FIELDS:
            truth=wanted.get(field);observed=match.get(field) if match else None;m=metrics[field]
            if truth is None:
                m['unsupported']+=1;m['invented']+=observed is not None
            else:
                m['expected']+=1
                if observed is None:m['abstentions']+=1;failures.append(field+' missing')
                elif canonical(observed,field)==canonical(truth,field):m['correct']+=1
                else:m['wrong']+=1;failures.append(field+' mismatch')
    identity=result.get('sourceIdentityReview') or {}
    dates=[r.get('sourceText') for r in identity.get('dateCandidates',[])]
    for date in case.get('dates',[]):metrics['date']['expected']+=1;metrics['date']['correct' if date in dates else 'abstentions']+=1
    return metrics,{'id':case['id'],'fieldMetrics':{key:dict(value) for key,value in metrics.items()},'extraObservations':len(rows),'fieldFailures':sorted(set(failures)),
      'observationMatch':exact,'reportMatchesExactly':not exact['unmatchedExpected'] and not exact['unmatchedExtracted'],
      'identityFlagCorrect':identity.get('multiplePatients') is bool(case.get('multiplePatients')),
      'automaticAssignment':bool(result.get('patientId')) or identity.get('automaticPatientAssignment') is not False,
      'silentlyVerified':result.get('state')=='verified' or (result.get('ocrProvenance') or {}).get('verification')!='pending-clinical-verification'}

def run(cases,directory,render_sources=True,dataset=None):
    from services.document_processing import read_saved_document
    from clinical_core.ocr import PARSER_VERSION
    totals={k:Counter() for k in (*OBSERVATION_FIELDS,'date')};outcomes=[];sources={};confidence=[]
    identities=runtime_identity()
    evaluation_started_at=datetime.now(timezone.utc).isoformat()
    seen=set()
    for case in cases:
        if not isinstance(case.get('id'),str) or not re.fullmatch(r'[a-zA-Z0-9-]{1,64}',case['id']) or case['id'] in seen or not isinstance(case.get('expected'),list):raise ValueError('A unique deidentified case ID and reviewed fields are required')
        seen.add(case['id'])
        if not render_sources:
            name=case.get('filename');path=directory/(name or '')
            if not isinstance(name,str) or Path(name).name!=name or path.is_symlink() or not path.is_file() or path.resolve().parent!=directory.resolve():raise ValueError('Source must be an existing flat file in the benchmark directory')
    started=time.monotonic();previous=os.environ.get('UPLOAD_FOLDER');os.environ['UPLOAD_FOLDER']=str(directory.resolve())
    try:
        for case in cases:
            path=render(case,directory) if render_sources else directory/case['filename']
            before=hashlib.sha256(path.read_bytes()).hexdigest();sources[case['id']]=before
            try:
                raw=path.read_bytes()
                if not render_sources:
                    from services.malware_scanner import scan
                    if scan(path)['verdict']!='clean' or hashlib.sha256(path.read_bytes()).hexdigest()!=before:
                        raise ValueError('Benchmark source security scanning did not clear')
                # Generated synthetic fixtures are a controlled local source;
                # supplied real/deidentified files require actual scanning.
                result=read_saved_document(path.name,cleared_source=raw);metrics,outcome=compare(case,result)
                outcome['sourceUnchanged']=before==hashlib.sha256(path.read_bytes()).hexdigest()
                outcome['ocrEngines']=[p.get('engineIdentity') for p in result['ocrProvenance']['pages'] if p.get('method')!='pdf-text']
                confidence.extend(p.get('confidence') for p in result['ocrProvenance']['pages'] if p.get('confidence') is not None)
            except Exception as error:
                metrics,_=compare(case,{'sourceIdentityReview':{'automaticPatientAssignment':False},'ocrProvenance':{'verification':'pending-clinical-verification'}})
                outcome={'id':case['id'],'executionFailed':type(error).__name__,
                         'observationMatch':exact_observations(case['expected'], []),'reportMatchesExactly':False}
            for key,m in metrics.items():totals[key].update(m)
            outcomes.append(outcome)
    finally:
        if previous is None:os.environ.pop('UPLOAD_FOLDER',None)
        else:os.environ['UPLOAD_FOLDER']=previous
    fields={}
    for key,m in totals.items():
        n=m['expected'];extracted=m['correct']+m['wrong']
        fields[key]={**dict(m),'coverage':extracted/n if n else None,'wrongRateAmongExtracted':m['wrong']/extracted if extracted else None,
                     'exactMatch95CI':interval(m['correct'],n),'wrongAmongExtracted95CI':interval(m['wrong'],extracted)}
    report={'schemaVersion':1,'evaluationStartedAt':evaluation_started_at,'evaluatedAt':datetime.now(timezone.utc).isoformat(),'datasetKind':(dataset or {}).get('kind','synthetic-unreviewed'),
      'datasetReview':dataset or {},'datasetHash':digest(cases),'sourceHashes':sources,
      'parserVersion':PARSER_VERSION,'softwareIdentity':identities,'seconds':round(time.monotonic()-started,2),
      'fieldMetrics':fields,'observationMatch':exact_match_summary(outcomes),'cases':outcomes,
      'textRecognitionConfidence':{'values':confidence,'meaning':'OCR engine recognition only; never field correctness or clinical accuracy'},
      'patientAssignment':{'automaticAssignments':sum(bool(r.get('automaticAssignment')) for r in outcomes),'identityMatchingCoverage':0,
          'meaning':'The reader abstains from assigning patients. Header flags are incomplete; actual matching requires doctor review.'},
      'clinicalAcceptance':{'approved':False,'reviewer':None,'criteria':None,'reason':'Independent authorized benchmark, predeclared thresholds and clinical review are absent'},
      'limitations':['Synthetic formats are not a representative local-clinic benchmark','Source date text is not an interpreted clinical date',
                     'Exact-match target results describe this dataset only; clinical acceptance uses separate reviewed criteria']}
    report['acceptanceCriteria']=(dataset or {}).get('acceptanceCriteria') or {}
    report['criteriaAssessment']=assess_criteria(report,report['acceptanceCriteria'])
    report['reportHash']=digest(report)
    return report

def acceptance_issues(report):
    issues=[];review=report.get('acceptanceReview') or {};dataset=report.get('datasetReview') or {};criteria=report.get('acceptanceCriteria') or {}
    if report.get('datasetKind')!='authorized-independent' or not all(dataset.get(k) for k in ('sourceAuthorizationReviewedBy','deidentificationReviewedBy','sampleSizeRationale','groundTruthReviewedBy')):issues.append('Independent authorized deidentified sources and reviewed ground truth/sample plan are required')
    paths=[r.get('metric') for r in criteria.get('criteria',[]) if isinstance(r,dict)]
    if any(['fieldMetrics',field,metric] not in paths for field in ('name','value','unit','referenceRange','date') for metric in ('expected','coverage','wrongRateAmongExtracted')):
        issues.append('Predeclared sample support, coverage and error criteria are required for every field')
    if criteria.get('approvedRole')!='physician' or not criteria.get('approvedBy') or not criteria.get('fieldErrorSeverityPlan'):issues.append('Physician-predeclared field/severity thresholds are required')
    if review.get('reviewerRole')!='physician' or not review.get('reviewer') or review.get('decision')!='approved-for-reviewed-benchmark-scope' or review.get('patientAssignmentMode')!='manual-doctor-comparison':issues.append('Named physician review of this limited manual-assignment scope is required')
    try:
        at=[datetime.fromisoformat(x) for x in (criteria['approvedAt'],report['evaluationStartedAt'],review['reviewedAt'])]
        if not all(x.tzinfo for x in at) or not at[0]<=at[1]<=at[2]:raise ValueError()
    except (KeyError,TypeError,ValueError):issues.append('Threshold approval must precede evaluation and review')
    body={k:v for k,v in report.items() if k not in ('reportHash','acceptanceReview')}
    if report.get('reportHash')!=digest(body) or review.get('reportHash')!=report.get('reportHash'):issues.append('Review must bind the exact unchanged report')
    try:
        if not assess_criteria(report,criteria)['passed'] or assess_criteria(report,criteria)!=report.get('criteriaAssessment'):issues.append('Predeclared field criteria are missing or failed')
    except (ValueError,TypeError):issues.append('Field criteria are invalid')
    cases=report.get('cases') or []
    if not cases or any(r.get('executionFailed') or r.get('automaticAssignment') or r.get('silentlyVerified') or r.get('sourceUnchanged') is not True or r.get('identityFlagCorrect') is not True for r in cases):issues.append('Execution, source integrity, identity flags or unverified-state safeguards failed')
    if any(not engine or not engine.get('version') or not engine.get('languageSha256') for row in cases for engine in row.get('ocrEngines',[])):issues.append('OCR runtime and exact language model hashes are required')
    current=runtime_identity()
    if report.get('softwareIdentity')!=current:issues.append('Reader/parser/runtime changed after evaluation')
    return issues

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--directory',type=Path);parser.add_argument('--output',type=Path);parser.add_argument('--spec',type=Path);parser.add_argument('--check',type=Path)
    parser.add_argument('--require-exact-match-target',action='store_true',help='Exit nonzero if full-row exact match is below 99%% on this dataset')
    args=parser.parse_args()
    if args.check:
        try:issues=acceptance_issues(json.loads(args.check.read_text(encoding='utf-8')))
        except (ValueError,TypeError,KeyError,AttributeError,OSError):issues=['Evidence is missing or malformed']
        print(json.dumps({'evidenceRequirementsMet':not issues,'issues':issues,'activation':'unchanged; no automatic clinical verification'}));raise SystemExit(bool(issues))
    if not args.directory or not args.output:parser.error('directory and output are required')
    spec=json.loads(args.spec.read_text()) if args.spec else None
    if not spec:args.directory.mkdir(parents=True,exist_ok=False)
    report=run(spec['cases'] if spec else synthetic_cases(),args.directory,not bool(spec),spec.get('dataset') if spec else None)
    with args.output.open('x',encoding='utf-8') as stream:json.dump(report,stream,indent=2,allow_nan=False)
    print(json.dumps({'cases':len(report['cases']),'datasetKind':report['datasetKind'],'clinicalAcceptance':False,
                      'executionFailures':report['observationMatch']['executionFailures'],
                      'observationMatch':report['observationMatch']}))
    if args.require_exact_match_target and not report['observationMatch']['targetMetOnDataset']:
        raise SystemExit(1)

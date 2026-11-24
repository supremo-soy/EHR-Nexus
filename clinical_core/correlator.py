"""Stateless shared clinical engine. Authorized context is supplied by the gateway.

Ranking scores are unvalidated ordering aids, never patient probabilities.
"""
from datetime import date, datetime
import hashlib
import html
import json
import math
import re
from . import ENGINE_VERSION, CONTRACT_VERSION
from .model_loader import ModelLoader
from .nlp import extract_findings, finding_map, eligible_finding, mark_conflicts, NLP_VERSION
from .constants import VOCABULARY_MAPPINGS
from .evidence_ranking import load_policy, rank_evidence
from .finding_review import REVIEW_FIELDS, identify_findings, apply_reviews, notes_hash
from .risk_scores import calculate_news2_score, calculate_qsofa_score, calculate_ascvd_risk, systolic
from .input_validation import vital_issues, ClinicalInputError

MAXIMUM_PAST_VISITS = 40


def plain(value):
    return re.sub(r'<[^>]+>', ' ', str(value or '')).lower()

def object_context(value, label):
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ClinicalInputError(f'{label} must be an object.')
    return value


def context_rows(value, label):
    if value is None:
        return []
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise ClinicalInputError(f'{label} must be a list of objects.')
    return value


def correlate_diagnostics(patient_info, history, current):
    patient = object_context(patient_info, 'Patient context')
    current = object_context(current, 'Current consultation')
    vitals = object_context(current.get('vitals'), 'Vitals')
    issues = vital_issues({**vitals, **current})
    if issues:
        raise ClinicalInputError('; '.join(issue['message'] for issue in issues))
    context = object_context(current.get('clinicalContext'), 'Clinical context')
    # No database client exists in this module: remote and local receive identical facts.
    labs = context_rows(context.get('laboratories'), 'Laboratory reports')
    patient_ids = context.get('patientIds', [patient.get('id')])
    if not isinstance(patient_ids, list):
        raise ClinicalInputError('Patient IDs must be a list.')
    labs = [{**lab, 'biomarkers': context_rows(lab.get('biomarkers'), 'Laboratory biomarkers')}
            for lab in labs if lab.get('state') == 'verified' and lab.get('patientId') in patient_ids]
    if history is not None and not isinstance(history, (list, tuple)):
        raise ClinicalInputError('Consultation history must be a list.')
    history = history or []
    for row in history:
        if isinstance(row, dict):
            object_context(row.get('soap'), 'Historical SOAP note')
    loader = ModelLoader()
    loaded = loader.load_models()
    rules = loader.disease_symptoms
    # Evidence engine v5 (knowledge base) reads the notes; the previous keyword
    # engine runs only as a recorded comparison further below.
    from .evidence_engine import load_knowledge, note_findings, measured_findings_for, rank_in_legacy_shape
    knowledge = load_knowledge()
    mapping = knowledge['mapping']
    findings = note_findings(current, mapping)
    amended_notes = [str(row.get("id", index)) for index, row in enumerate(history or [])
                     if isinstance(row, dict) and row.get("addenda")]
    # Free-text corrections are not machine-adjudicated replacements. Preserve
    # the context, but require review before using the original note as evidence.
    # The most recent visits are enough for context; they inform the display, not the score.
    historical_findings = [item for index, row in list(enumerate(history or []))[-MAXIMUM_PAST_VISITS:] if isinstance(row, dict) and not row.get('addenda')
                           for field in ('subjective', 'objective')
                           for item in extract_findings((row.get('soap') or row).get(field), mapping,
                               source=f"history:{row.get('id', index)}:{field}", historical=True, patterns=knowledge['patterns'], drop_contained=True)]
    policy = load_policy()
    reviews = context_rows(context.get('findingReviews'), 'Finding reviews')
    for review in reviews:
        if (not isinstance(review.get('id'), str) or not isinstance(review.get('findingId'), str)
                or not isinstance(review.get('original'), dict) or not isinstance(review.get('corrected'), dict)
                or set(review['original']) != set(REVIEW_FIELDS) or set(review['corrected']) != set(REVIEW_FIELDS)
                or any(review[version][field] not in allowed for version in ('original', 'corrected')
                       for field, allowed in REVIEW_FIELDS.items())):
            raise ClinicalInputError('Finding review is malformed.')
    findings = apply_reviews(identify_findings(findings, current), reviews)
    findings = findings + measured_findings_for(patient, current, labs)
    ranked, coverage = rank_in_legacy_shape(findings, historical_findings, knowledge, labs, patient,
                                            context_rows(context.get('activeMedications'), 'Active medications'))
    coverage = {**coverage, 'historicalAmendmentReviewRequired': bool(amended_notes),
                'amendedNoteIds': amended_notes, 'amendedHistoryPolicy': 'exclude-from-ranking-pending-clinician-review'}
    # The current research workflow is adult, non-pregnancy internal medicine.
    # Unknown demographics remain explicitly unvalidated; known exclusions abstain.
    scope_issues=[]
    recorded_age=patient.get('age')
    if recorded_age is not None and (isinstance(recorded_age,bool) or not isinstance(recorded_age,(int,float)) or not math.isfinite(recorded_age) or recorded_age<16):
        scope_issues.append('Age is outside the adult research scope or invalid')
    if current.get('isPregnant',patient.get('isPregnant')) is True:
        scope_issues.append('Pregnancy is outside the research ranking scope')
    if scope_issues:
        ranked=[];coverage={**coverage,'abstained':True,'scopeIssues':scope_issues}
    # Only explicitly reviewed report flags, with a source unit, supply abnormal findings.
    lab_evidence = [f"{bm.get('name')}: {bm.get('value')} {bm.get('unit')} ({bm.get('status')}) [report {lab.get('id')}]"
                    for lab in labs for bm in lab.get('biomarkers', []) if bm.get('unit') and str(bm.get('status')).lower() in ('high', 'low', 'abnormal')]
    v = {**vitals, **current}
    v.update(age=patient.get('age'), isPregnant=current.get('isPregnant', patient.get('isPregnant')))
    news = calculate_news2_score(v)
    qsofa = calculate_qsofa_score(v, current.get('mentalStatus'))
    age = patient.get('age')
    factors = {**object_context(patient.get('cardiovascularInputs'), 'Patient cardiovascular inputs'),
               **object_context(current.get('cardiovascularInputs'), 'Current cardiovascular inputs')}
    lipid_values, lipid_source = {}, None
    for lab in sorted(labs, key=lambda l: (str(l.get('collectedAt') or l.get('reportedAt') or l.get('date') or ''), l.get('id', ''))):
        panel = {}
        for bm in lab.get('biomarkers', []):
            name, unit = str(bm.get('name', '')).lower(), bm.get('unit')
            try:
                value = float(bm.get('value'))
                if not math.isfinite(value) or unit not in ('mg/dL', 'mmol/L'):
                    continue
                if unit == 'mmol/L':
                    value *= 38.67
                if name in ('total cholesterol', 'cholesterol, total'):
                    panel['total'] = value
                elif name in ('hdl', 'hdl cholesterol', 'hdl-c', 'high-density lipoprotein (hdl)'):
                    panel['hdl'] = value
            except (ValueError, TypeError):
                continue
        # Do not assemble a synthetic panel from measurements on different reports.
        if set(panel) == {'total', 'hdl'}:
            lipid_values = panel
            lipid_source = {'reportId': lab.get('id'), 'collectedAt': lab.get('collectedAt') or lab.get('date'),
                            'reportedAt': lab.get('reportedAt'), 'normalizedUnit': 'mg/dL'}
    bp = None
    try:
        bp = systolic(v)
    except (ValueError, TypeError):
        pass
    # Sex, cohort and established ASCVD history are recorded explicitly, not inferred.
    risk, category = calculate_ascvd_risk(age, current.get('sexAtBirth') or patient.get('sexAtBirth'), bp,
        lipid_values.get('total'), lipid_values.get('hdl'), factors.get('isSmoker'), factors.get('hasDiabetes'), factors.get('onBpMeds'),
        population=factors.get('pceCohort'), has_ascvd=factors.get('hasASCVD'))
    provenance = {'engineVersion': ENGINE_VERSION, 'contractVersion': CONTRACT_VERSION, 'modelVersion': loader.model_version,
                  'modelArtifactHashes': getattr(loader, 'artifact_hashes', {}),
                  'executionPath': 'shared-core', 'calibrated': False, 'clinicalValidation': 'pending-independent-review',
                  'mlStatus': 'available' if loaded else 'disabled', 'mlReason': loader.disabled_reason,
                  'contextStatus': context.get('status', 'not-supplied'), 'verifiedLabCount': len(labs), 'nlpVersion': NLP_VERSION, 'rankingPolicyVersion': knowledge['version'], 'rankingPolicyHash': knowledge['hash'],
                  'knowledgeStatus': knowledge['status'], 'ruleSetHash': knowledge['hash']}
    from .governance import software_identity
    from .validation import digest
    provenance['softwareIdentityHash']=digest(software_identity())
    context_hash = hashlib.sha256(json.dumps([patient, history, current], sort_keys=True, default=str).encode()).hexdigest()
    candidates = []
    for ranked_item in ranked:
        disease = ranked_item['name']
        matched, historical = ranked_item['matches'], ranked_item['historicalMatches']
        vocab = VOCABULARY_MAPPINGS.get(disease, {})
        summary = ('Can\'t-miss condition to rule out. ' if ranked_item['cantMiss'] else '') + f"Supported by: {', '.join(matched)}."
        if ranked_item['definingFindings']:
            summary += f" Meets a diagnostic criterion by itself: {', '.join(ranked_item['definingFindings'])}."
        if ranked_item['unexplained']:
            summary += f" Not explained by this condition: {', '.join(ranked_item['unexplained'][:4])}."
        if ranked_item['warningSigns']:
            summary += f" Warning signs present: {', '.join(ranked_item['warningSigns'])}. {ranked_item['warningNote']}"
        if ranked_item['conditionNote']:
            summary += ' ' + ranked_item['conditionNote']
        lab_support = [f['sourceText'] for f in ranked_item['evidence']['supporting'] if str(f.get('source', '')).startswith('lab:')]
        candidates.append({'condition': f'Consider: {disease}', 'rankingScore': ranked_item['rankingScore'],
            'scoreMeaning': 'Weighted evidence ordering score; not a probability', 'evidence': ranked_item['evidence'],
            'probability': None, 'confidence': 'Unvalidated evidence ranking (knowledge base pending physician review)',
            'summary': summary, 'cantMiss': ranked_item['cantMiss'], 'resultEstablished': ranked_item['resultEstablished'], 'beyondTop': ranked_item['beyondTop'],
            'unexplainedFindings': ranked_item['unexplained'], 'warningSigns': ranked_item['warningSigns'],
            'knowledgeSources': ranked_item['sources'],
            'matches': matched, 'historicalMatches': historical, 'hasHistoricalCorrelation': bool(historical),
            # recommendedMeds stays empty: no automated treatment selection. treatmentReference is a screened guideline lookup.
            'recommendedMeds': [],
            'recommendedLabs': [test['name'] for test in ranked_item['recommendedTests'] if test['status'] == 'suggested'],
            'recommendedTests': ranked_item['recommendedTests'], 'testsSource': ranked_item['testsSource'], 'testsNote': ranked_item['testsNote'],
            'treatmentReference': ranked_item['treatmentReference'],
            'featureWeights': [],
            'xaiBreakdown': {'attributionStatus': 'unavailable', 'symptomsEvidence': matched, 'historyEvidence': historical, 'labEvidence': lab_support},
            'icd10Code': ranked_item['icd10'] or vocab.get('icd10'), 'snomedCode': vocab.get('snomed')})
    # Approved model output is reported separately; it cannot bypass evidence thresholds.
    approved_scope=getattr(loader,'approved_scope',{})
    eligible_model_input=(not scope_issues and isinstance(age,(int,float)) and not isinstance(age,bool) and math.isfinite(age)
        and approved_scope.get('minimumAge',math.inf)<=age<=approved_scope.get('maximumAge',-math.inf)
        and patient.get('ageProvenance') in ('reported','derived-from-dob')
        and patient.get('sexAtBirth') in approved_scope.get('allowedSexAtBirth',[])
        and current.get('isPregnant',patient.get('isPregnant')) is False)
    provenance['mlInputStatus']='eligible-for-recorded-scope' if loaded and eligible_model_input else 'not-evaluated-outside-or-incomplete-scope' if loaded else 'model-disabled'
    if loaded and eligible_model_input:
        try:
            import pandas as pd
            features = {name.title(): int(any(f['concept'] == name and eligible_finding(f) for f in findings)) for name in finding_map()}
            features.update(Age=age, Gender_enc=loader.encoder_gender.transform([patient['sexAtBirth'].capitalize()])[0])
            frame = pd.DataFrame([features])
            columns = list(loader.rf_model.feature_names_in_)
            if set(columns) == set(frame.columns):
                probabilities = loader.rf_model.predict_proba(frame[columns])[0]
                for cls, raw in zip(loader.rf_model.classes_, probabilities):
                    disease = str(loader.encoder_disease.inverse_transform([cls])[0])
                    item = next((c for c in candidates if c['condition'] == f'Consider: {disease}'), None)
                    if item and disease in approved_scope.get('includedConditions',[]):
                        item['rawModelScore'] = float(raw)
                        item['rawModelScoreMeaning'] = 'Separate uncalibrated research model output; does not alter the evidence ranking'
            else:
                provenance.update(mlStatus='incompatible-features', mlReason='Model input schema does not match the engine')
        except Exception:
            provenance.update(mlStatus="unavailable", mlReason="Approved model could not evaluate this input; no model score was used")
    # Comparison only: the previous keyword engine's suggestion names are recorded
    # so the two engines can be compared later. It never changes the output.
    try:
        old_mapping = finding_map(kw for keywords in rules.values() for kw in keywords)
        old_findings = mark_conflicts([item for field in ('subjective', 'objective')
                                       for item in extract_findings(current.get(field), old_mapping, source=field)])
        previous, _ = rank_evidence(rules, old_mapping, old_findings, [], policy)
        provenance['previousEngine'] = {'engineVersion': '3.3.0', 'suggestions': [row['name'] for row in previous[:3]]}
    except Exception as error:
        provenance['previousEngine'] = {'status': 'unavailable', 'reason': type(error).__name__}
    # Already ordered: the top three, then dangerous conditions that also fit, then conditions a result establishes.
    if not candidates:
        candidates = [{'condition': 'Insufficient evidence for a diagnostic ranking', 'rankingScore': None, 'probability': None,
                       'confidence': 'Unavailable', 'summary': ('Ranking unavailable: '+ '; '.join(scope_issues)+'. Use clinician assessment; this does not exclude disease.' if scope_issues else f"No condition meets the configured evidence threshold of {policy['minimumCurrentGroups']} independent current finding groups. Review missing or conflicting findings; this does not exclude disease."), 'matches': [],
                       'recommendedMeds': [], 'recommendedLabs': [], 'featureWeights': []}]
    for item in candidates:
        if amended_notes:
            item['summary'] += ' Signed amendments require clinician review; amended notes were excluded from historical evidence scoring.'
        item.update(provenance=provenance, findingEvidence=findings, historicalFindingEvidence=historical_findings,
                    coverage=coverage, notesHash=notes_hash(current), findingReviews=context.get('findingReviews', []),
                    reviewedLabContext=lab_evidence,
                    contextHash=context_hash, predictionId=hashlib.sha256((context_hash + item['condition'] + ENGINE_VERSION + policy['hash'] + provenance['ruleSetHash']).encode()).hexdigest(),
                    news2Risk=news, qsofaRisk=qsofa, ascvdRisk={'score': risk, 'category': category, 'method': '2013 PCE', 'lipidSource': lipid_source,
                    'guidelineStatus':'historical-reference-only','currentGuidelineReference':'https://www.acc.org/Guidelines/Hubs/Dyslipidemia',
                    'limitation': 'Historical PCE reference only. The 2026 ACC/AHA dyslipidemia guideline recommends PREVENT-ASCVD for primary-prevention lipid decisions. PREVENT is not implemented here. Local population calibration and panel freshness are not established; clinician review is required.'})
    return candidates

def correlate_laboratories(previous_results, current_results):
    return []

def analyze_trends(lab_history):
    return []

def generate_suggestion(field, patient_info, soap_data):
    if field != 'assessment':
        return '<p>Use clinician-authored plans and the prescribing review workflow. Automated treatment suggestions are unavailable.</p>'
    correlations = correlate_diagnostics(patient_info, [], soap_data)
    return '<ul>' + ''.join('<li>' + html.escape(item['condition'] + ': ' + item['summary']) + '</li>' for item in correlations) + '</ul>'

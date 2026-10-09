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
from .nlp import is_negated, extract_symptoms
from .constants import VOCABULARY_MAPPINGS
from .risk_scores import calculate_news2_score, calculate_qsofa_score, calculate_ascvd_risk, systolic

def plain(value):
    return re.sub(r'<[^>]+>', ' ', str(value or '')).lower()

def correlate_diagnostics(patient_info, history, current):
    patient, current = patient_info or {}, current or {}
    context = current.get('clinicalContext') or {}
    # No database client exists in this module: remote and local receive identical facts.
    labs = context.get('laboratories') or []
    labs = [lab for lab in labs if lab.get('state') == 'verified' and lab.get('patientId') in context.get('patientIds', [patient.get('id')])]
    loader = ModelLoader()
    loaded = loader.load_models()
    text = plain(current.get('subjective')) + ' ' + plain(current.get('objective'))
    past = ' '.join(plain((row.get('soap') or row).get('subjective')) for row in history or [] if isinstance(row, dict))
    rules = loader.disease_symptoms
    # Only explicitly reviewed report flags, with a source unit, supply abnormal findings.
    lab_evidence = [f"{bm.get('name')}: {bm.get('value')} {bm.get('unit')} ({bm.get('status')}) [report {lab.get('id')}]"
                    for lab in labs for bm in lab.get('biomarkers', []) if bm.get('unit') and str(bm.get('status')).lower() in ('high', 'low', 'abnormal')]
    v = {**(current.get('vitals') or {}), **{k: value for k, value in current.items() if value is not None and value != ''}}
    v.update(age=patient.get('age'), isPregnant=current.get('isPregnant', patient.get('isPregnant')))
    news = calculate_news2_score(v)
    qsofa = calculate_qsofa_score(v, current.get('mentalStatus'))
    age = patient.get('age')
    factors = {**(patient.get('cardiovascularInputs') or {}), **(current.get('cardiovascularInputs') or {})}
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
                  'executionPath': 'shared-core', 'calibrated': False, 'clinicalValidation': 'pending-independent-review',
                  'mlStatus': 'available' if loaded else 'disabled', 'mlReason': loader.disabled_reason,
                  'contextStatus': context.get('status', 'not-supplied'), 'verifiedLabCount': len(labs)}
    context_hash = hashlib.sha256(json.dumps([patient, history, current], sort_keys=True, default=str).encode()).hexdigest()
    candidates = []
    for disease, keywords in rules.items():
        matched = sorted({kw for kw in keywords if kw in text and not is_negated(text, [kw])})
        historical = sorted({kw for kw in keywords if kw in past and not is_negated(past, [kw])})
        if not matched:
            continue
        score = len(matched) + len(historical)
        vocab = VOCABULARY_MAPPINGS.get(disease, {})
        candidates.append({'condition': f'Consider: {disease}', 'rankingScore': score, 'scoreMeaning': 'Matched finding count; not a probability',
            'probability': None, 'confidence': 'Unvalidated ranking', 'summary': f"Matched documented findings: {', '.join(matched)}. Clinician assessment is required.",
            'matches': matched, 'historicalMatches': historical, 'hasHistoricalCorrelation': bool(historical),
            'recommendedMeds': [], 'recommendedLabs': [], 'featureWeights': [],
            'xaiBreakdown': {'attributionStatus': 'unavailable', 'symptomsEvidence': matched, 'historyEvidence': historical, 'labEvidence': lab_evidence},
            'icd10Code': vocab.get('icd10'), 'snomedCode': vocab.get('snomed')})
    # Reviewed ML can supply an additional raw ordering score, not a calibrated probability.
    if loaded and isinstance(age, (int, float)) and patient.get('ageProvenance') not in ('unknown', 'invalid-dob', 'legacy-unverified') and patient.get('sexAtBirth') in ('male', 'female'):
        try:
            import pandas as pd
            features = extract_symptoms(text)
            features.update(Age=age, Gender_enc=loader.encoder_gender.transform([patient['sexAtBirth'].capitalize()])[0])
            frame = pd.DataFrame([features])
            columns = list(loader.rf_model.feature_names_in_)
            if set(columns) == set(frame.columns):
                probabilities = loader.rf_model.predict_proba(frame[columns])[0]
                for cls, raw in zip(loader.rf_model.classes_, probabilities):
                    disease = str(loader.encoder_disease.inverse_transform([cls])[0])
                    item = next((c for c in candidates if c['condition'] == f'Consider: {disease}'), None)
                    if item:
                        item['rawModelScore'] = float(raw)
                        item['rankingScore'] += float(raw)
                        item['scoreMeaning'] = 'Matched finding count plus an uncalibrated model ordering score; not a probability'
            else:
                provenance.update(mlStatus='incompatible-features', mlReason='Model input schema does not match the engine')
        except Exception:
            provenance.update(mlStatus="unavailable", mlReason="Approved model could not evaluate this input; no model score was used")
    candidates.sort(key=lambda c: (-c['rankingScore'], c['condition']))
    if not candidates:
        candidates = [{'condition': 'Insufficient evidence for a diagnostic ranking', 'rankingScore': None, 'probability': None,
                       'confidence': 'Unavailable', 'summary': 'Record measured findings and use clinician assessment.', 'matches': [],
                       'recommendedMeds': [], 'recommendedLabs': [], 'featureWeights': []}]
    for item in candidates[:3]:
        item.update(provenance=provenance, contextHash=context_hash, predictionId=hashlib.sha256((context_hash + item['condition'] + ENGINE_VERSION).encode()).hexdigest(),
                    news2Risk=news, qsofaRisk=qsofa, ascvdRisk={'score': risk, 'category': category, 'method': '2013 PCE', 'lipidSource': lipid_source, 'limitation': 'Review the original panel and its date; freshness and local population validity are not established.'})
    return candidates[:3]

def correlate_laboratories(previous_results, current_results):
    return []

def analyze_trends(lab_history):
    return []

def generate_suggestion(field, patient_info, soap_data):
    if field != 'assessment':
        return '<p>Use clinician-authored plans and the prescribing review workflow. Automated treatment suggestions are unavailable.</p>'
    correlations = correlate_diagnostics(patient_info, [], soap_data)
    return '<ul>' + ''.join('<li>' + html.escape(item['condition'] + ': ' + item['summary']) + '</li>' for item in correlations) + '</ul>'

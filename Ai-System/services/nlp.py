"""
Clinical Natural Language Processing (NLP) & Clinical Negation Detection Engine.
"""

from .constants import DEFAULT_SYMPTOMS_MAP

def is_negated(text, keywords):
    """
    Checks if a symptom keyword is negated in the text.
    For example: "denies fever", "no cough", "without difficulty breathing".
    """
    if not text:
        return False
    text = text.lower()
    for kw in keywords:
        idx = text.find(kw)
        while idx != -1:
            # Look at the 25 characters preceding the keyword
            start = max(0, idx - 25)
            context = text[start:idx]
            
            # Common negation patterns preceding the symptom
            negations = ["no ", "not ", "denies ", "denied ", "negative for ", "without ", "never ", "free of ", "rule out "]
            if any(neg in context for neg in negations):
                return True
            idx = text.find(kw, idx + 1)
    return False

def extract_symptoms(text, symptoms_map=None):
    """
    Extracts structured binary symptom presence from clinical free-text with negation filtering.
    """
    if symptoms_map is None:
        symptoms_map = DEFAULT_SYMPTOMS_MAP
        
    text_clean = str(text).lower() if text else ""
    extracted_symptoms = {}
    for sym_name, keywords in symptoms_map.items():
        has_symptom = any(kw in text_clean for kw in keywords)
        extracted_symptoms[sym_name.title()] = 1 if has_symptom and not is_negated(text_clean, keywords) else 0
        
    return extracted_symptoms

def summarize_notes(consultations):
    """
    Generates a concise timeline-based clinical summary of past visits.
    """
    summaries = []
    try:
        for c in consultations:
            date = c.get('date', 'Unknown Date')
            soap = c.get('soap', {})
            sub = soap.get('subjective', '')
            obj = soap.get('objective', '')
            assess = soap.get('assessment', '')
            plan = soap.get('plan', '')
            
            complaints = []
            sub_lower = sub.lower()
            if "fever" in sub_lower: complaints.append("fever")
            if "cough" in sub_lower: complaints.append("cough")
            if "pain" in sub_lower: complaints.append("pain")
            if "shortness of breath" in sub_lower or "dyspnea" in sub_lower: complaints.append("shortness of breath")
            
            diagnosis = assess.replace('<p>', '').replace('</p>', '').replace('<b>', '').replace('</b>', '').strip()
            if not diagnosis:
                diagnosis = "clinical evaluation"
                
            summary = f"Presented with {', '.join(complaints) if complaints else 'general symptoms'}. Evaluated for {diagnosis}."
            if plan:
                clean_plan = plan.replace('<p>', '').replace('</p>', '').replace('<b>', '').replace('</b>', '').strip()
                summary += f" Plan included: {clean_plan[:60]}..."
                
            summaries.append({
                "date": date,
                "summary": summary,
                "doctor": c.get('doctor', 'Attending Physician')
            })
    except Exception as e:
        print(f"Error in note summarizer: {e}")
    return summaries

"""Load only reviewed, hash-pinned models with an exact compatible runtime."""
import hashlib
import json
import os
from pathlib import Path
import threading
from . import ENGINE_VERSION

class ModelLoader:
    _instance = None
    _lock = threading.RLock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                obj = super().__new__(cls)
                obj.rf_model = obj.encoder_disease = obj.encoder_gender = None
                obj.encoder_bp = obj.encoder_chol = None
                obj.loaded = False
                obj.disease_symptoms = {}
                obj.model_version = None
                obj.artifact_hashes = {}
                obj.approved_scope = {}
                obj.disabled_reason = 'Independent validation and clinical release approval are absent'
                cls._instance = obj
            return cls._instance

    def load_models(self):
        with self._lock:
            enabled=os.environ.get('CLINICAL_ML_ENABLED','false')=='true'
            if not enabled:
                self.loaded=False;self.artifact_hashes={};self.model_version=None
                self.rf_model=self.encoder_disease=self.encoder_gender=None
                self.approved_scope={}
                self.disabled_reason='Clinical ML is administratively disabled; evidence rankings remain unvalidated'
            if self.loaded and enabled:
                return True
            directory = Path(os.environ.get('CLINICAL_MODEL_DIR', Path(__file__).resolve().parents[1] / 'Ai-System' / 'models'))
            # Legacy keyword rules are unvalidated evidence rankings, not probabilities.
            rules = directory / 'disease_symptoms.json'
            self.disease_symptoms = {}
            try:
                if rules.exists():
                    parsed = json.loads(rules.read_text(encoding='utf-8'))
                    if not isinstance(parsed, dict) or any(not isinstance(k, str) or not isinstance(v, list) or any(not isinstance(kw, str) for kw in v) for k, v in parsed.items()):
                        raise ValueError('Invalid keyword schema')
                    self.disease_symptoms = parsed
            except (OSError, ValueError):
                self.disabled_reason = 'Keyword artifact is unavailable or invalid'
                return False
            if not enabled:return False
            try:
                card = json.loads((directory / 'release_manifest.json').read_text(encoding='utf-8'))
                import sklearn
                from .evidence_ranking import load_policy
                if card.get('rankingPolicyHash') != load_policy()['hash']:
                    raise ValueError('Ranking policy does not match the reviewed release')
                if (card.get('status') != 'approved' or card.get('engineVersion') != ENGINE_VERSION or
                    card.get('sklearnVersion') != sklearn.__version__ or not card.get('clinicalReviewer') or
                    not card.get('approvedAt') or not card.get('independentEvaluation') or
                    card.get('evaluationScope') != 'complete-hybrid-pipeline' or not card.get('modelVersion')):
                    raise ValueError('Release or runtime requirements not satisfied')
                evidence_name = card['independentEvaluation']
                if not isinstance(evidence_name, str) or Path(evidence_name).name != evidence_name:
                    raise ValueError('Evaluation must be a named release artifact')
                evidence_bytes = (directory / evidence_name).read_bytes()
                if hashlib.sha256(evidence_bytes).hexdigest() != card.get('artifactHashes', {}).get(evidence_name):
                    raise ValueError('Evaluation evidence hash mismatch')
                evidence = json.loads(evidence_bytes)
                from .validation import release_evidence_issues
                if release_evidence_issues(evidence, card, self.disease_symptoms):
                    raise ValueError('Evaluation identity or clinical acceptance requirements not satisfied')
                # Review records must bind real, packaged reference-case reports.
                for kind in ('calculatorReview','medicationReview'):
                    name=(card.get('referenceReports') or {}).get(kind)
                    if not isinstance(name,str) or Path(name).name!=name:
                        raise ValueError('A named reference-case artifact is required')
                    path=directory/name
                    if path.is_symlink() or path.stat().st_size>1024*1024:raise ValueError('Unsafe reference-case artifact')
                    content=path.read_bytes();hash_value=hashlib.sha256(content).hexdigest()
                    reviewed=evidence['acceptanceReview'][kind];resource=json.loads(content)
                    if (hash_value!=reviewed['referenceCaseReportHash'] or hash_value!=card['artifactHashes'].get(name) or
                        resource.get('status')!='clinically-reviewed' or resource.get('reviewer')!=reviewed['reviewer'] or
                        resource.get('reviewerRole')!=reviewed['reviewerRole'] or resource.get('softwareIdentity')!=evidence['softwareIdentity'] or
                        type(resource.get('cases')) is not int or resource['cases']<1 or resource.get('failed')!=0 or not resource.get('references')):
                        raise ValueError('Reference-case report identity, qualified review or acceptance does not match')
                if (evidence.get('engineVersion') != ENGINE_VERSION or evidence.get('evaluationScope') != 'complete-hybrid-pipeline' or
                    evidence.get('reviewDecision') != 'approved-for-intended-use' or not evidence.get('reviewedBy') or
                    not evidence.get('reviewRationale') or evidence.get('counts', {}).get('cases', 0) <= 0 or
                    not evidence.get('perCondition') or not evidence.get('subgroups')):
                    raise ValueError('Independent complete-pipeline evidence has not been clinically approved')
                required = ('disease_rf_model.pkl', 'encoder_disease.pkl', 'encoder_gender.pkl')
                for filename in (*required, 'disease_symptoms.json'):
                    if hashlib.sha256((directory / filename).read_bytes()).hexdigest() != card.get('artifactHashes', {}).get(filename):
                        raise ValueError('Artifact hash mismatch')
                import joblib
                self.rf_model, self.encoder_disease, self.encoder_gender = (joblib.load(directory / name) for name in required)
                self.model_version = card['modelVersion']
                self.approved_scope = card['clinicalScope']
                self.artifact_hashes = {name: card['artifactHashes'][name] for name in required}
                self.loaded = True
                self.disabled_reason = None
            except Exception:
                self.loaded = False
                self.artifact_hashes = {}
                self.model_version = None
                self.approved_scope = {}
                self.rf_model = self.encoder_disease = self.encoder_gender = None
                self.disabled_reason = 'No compatible approved release manifest; ML predictions disabled'
            return self.loaded


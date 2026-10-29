"""Synthetic ranking and audited-review workflow checks; no clinical acceptance claim."""
import copy
import unittest
from unittest.mock import patch
import test_phase1_access as fixtures
from clinical_core.correlator import correlate_diagnostics
from clinical_core.evidence_ranking import load_policy, rank_evidence
from clinical_core.nlp import extract_findings, finding_map
from clinical_core.finding_review import identify_findings, apply_reviews


class SyntheticLoader:
    disease_symptoms = {'Synthetic': ['cough','fever','nausea']}
    model_version = None
    disabled_reason = 'Synthetic fixture'
    def load_models(self): return False


class EvidenceTests(unittest.TestCase):
    def rank(self, text, rules, history=None):
        mapping=finding_map(word for words in rules.values() for word in words)
        return rank_evidence(rules,mapping,extract_findings(text,mapping),history or [],load_policy())

    def test_single_finding_related_duplicates_and_history_do_not_pass_gate(self):
        rules={'A':['cough','chronic cough','fever']}
        history=extract_findings('Fever.',historical=True)
        for text in ('Cough cough cough.', 'Chronic cough and cough.'):
            candidates,coverage=self.rank(text,rules,history)
            self.assertEqual(candidates,[])
            self.assertTrue(coverage['abstained'])
            self.assertTrue(coverage['withheldCandidates'])

    def test_missing_absent_and_conflicting_are_distinct(self):
        rules={'A':['cough','fever','nausea','vomiting']}
        rows,_=self.rank('Cough and fever. No nausea. Possible vomiting.',rules)
        evidence=rows[0]['evidence']
        self.assertEqual(evidence['missingFindings'],['vomiting'])
        self.assertEqual(evidence['conflicting'][0]['concept'],'nausea')
        self.assertEqual(evidence['uncertain'][0]['concept'],'vomiting')
        rows,_=self.rank('Cough and fever. No fever.',rules)
        self.assertEqual(rows,[])

    def test_shared_findings_have_less_ordering_weight_and_repeats_do_not_inflate(self):
        rules={'Specific':['fever','rash'], 'Broad':['fever','cough'], 'Other':['cough']}
        rows,_=self.rank('Fever, rash and cough.',rules)
        repeated,_=self.rank('Fever fever, rash rash and cough cough.',rules)
        self.assertEqual(rows[0]['name'],'Specific')
        self.assertEqual([(r['name'],r['rankingScore']) for r in rows],[(r['name'],r['rankingScore']) for r in repeated])

    def test_unmapped_findings_and_empty_library_are_explicit(self):
        rows,coverage=self.rank('Constipation.',{'A':['cough','fever']})
        self.assertEqual(rows,[])
        self.assertIn('constipation',coverage['unmappedFindings'])
        self.assertEqual(self.rank('Cough.',{})[1]['conditionCount'],0)

    def test_policy_change_invalidates_prediction_identity(self):
        with patch('clinical_core.correlator.ModelLoader',return_value=SyntheticLoader()):
            first=correlate_diagnostics({},[],{'subjective':'Cough and fever.'})[0]
            policy=load_policy();policy['hash']='changed-policy'
            with patch('clinical_core.correlator.load_policy',return_value=policy):
                second=correlate_diagnostics({},[],{'subjective':'Cough and fever.'})[0]
            self.assertNotEqual(first['predictionId'],second['predictionId'])
            self.assertIsNone(first['probability'])


class FindingReviewTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.Phase1AccessTests();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.db=self.fixture.db
        p=patch('routes.finding_reviews.atomic',side_effect=fixtures.memory_atomic);p.start();self.addCleanup(p.stop)
        p=patch('clinical_core.correlator.ModelLoader',return_value=SyntheticLoader());p.start();self.addCleanup(p.stop)
        self.notes={'subjective':'No fever. Cough today.'}
        self.result=correlate_diagnostics({'id':'record-a'},[],self.notes)
        self.db.data['tasks']['review-source']={'kind':'correlate','ownerId':'doctor-a','patientId':'record-a','status':'SUCCESS','result':self.result}
        finding=next(f for f in self.result[0]['findingEvidence'] if f['concept']=='fever')
        self.body={'findingId':finding['findingId'],'contextHash':self.result[0]['contextHash'],
                   'corrected':{'assertion':'affirmed','temporality':'current','experiencer':'patient'},
                   'reason':'Synthetic interpretation correction for test', 'requestId':'synthetic-correction-key'}

    def save(self,actor='doctor-a',body=None):
        return self.fixture.call(actor,'post','/ai/tasks/review-source/finding-reviews',json=body or self.body)

    def test_save_retry_audit_rerun_preserves_original_notes(self):
        first=self.save();self.assertEqual(first.status_code,201,first.json)
        second=self.save();self.assertEqual(first.json,second.json)
        self.assertEqual(len(self.db.data['ai_finding_reviews']),1)
        events=[e for e in self.db.data['auditLogs'].values() if e.get('action')=='AI_FINDING_INTERPRETATION_CORRECTED']
        self.assertEqual(len(events),1)
        self.assertNotIn('sourceText',events[0])
        response=self.fixture.call('doctor-a','post','/ai/correlate',json={'patient':{'id':'record-a'},'current':{**self.notes,'findingReviewIds':first.json['reviewIds']}})
        self.assertEqual(response.status_code,202,response.json)
        args=self.db.data['task_payloads'][response.json['taskId']]['args']
        result=correlate_diagnostics(args['0'],args['1'],args['2'])[0]
        self.assertIsNotNone(result['rankingScore'])
        self.assertEqual(args['2']['subjective'],self.notes['subjective'])
        fever=next(f for f in result['findingEvidence'] if f['concept']=='fever')
        self.assertEqual(fever['originalInterpretation']['assertion'],'negated')
        self.assertEqual(fever['assertion'],'affirmed')
        self.assertEqual(result['findingReviews'][0]['ownerId'],'doctor-a')

    def test_wrong_actor_patient_changed_notes_and_tampering_rejected(self):
        for actor in ('patient-a','secretary','doctor-b'):
            self.assertEqual(self.save(actor).status_code,403)
        bad={**self.body,'findingId':'made-up'};self.assertEqual(self.save(body=bad).status_code,400)
        bad={**self.body,'contextHash':'stale'};self.assertEqual(self.save(body=bad).status_code,409)
        good=self.save().json
        for actor,pid,notes,status in [('doctor-b','record-a',self.notes,403),('doctor-a','record-b',self.notes,403),('doctor-a','record-a',{'subjective':'Changed notes'},409)]:
            response=self.fixture.call(actor,'post','/ai/correlate',json={'patient':{'id':pid},'current':{**notes,'findingReviewIds':good['reviewIds']}})
            self.assertEqual(response.status_code,status,response.json)
        self.assertEqual(self.save(body={**self.body,'reason':'Changed correction request rationale'}).status_code,409)

    def test_client_cannot_supply_trusted_correction_objects(self):
        response=self.fixture.call('doctor-a','post','/ai/correlate',json={'patient':{'id':'record-a'},'current':{**self.notes,'clinicalContext':{'findingReviews':[self.body]}}})
        self.assertEqual(response.status_code,202)
        args=self.db.data['task_payloads'][response.json['taskId']]['args']
        self.assertEqual(args['2']['clinicalContext']['findingReviews'],[])


if __name__ == '__main__': unittest.main()

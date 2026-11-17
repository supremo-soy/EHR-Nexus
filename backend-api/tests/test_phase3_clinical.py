"""Synthetic reference and contract regressions; these are not clinical validation."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import test_phase1_access as access
from clinical_core.risk_scores import calculate_news2_score as news, calculate_qsofa_score as qsofa, calculate_ascvd_risk as pce
from clinical_core.safety import medication_review
from clinical_core.model_loader import ModelLoader
from clinical_core.correlator import correlate_diagnostics
from clinical_core.evaluation import evaluate_dataset

ROOT = Path(__file__).resolve().parents[2]
NORMAL = dict(rr=16, spo2=98, bp='120/80', hr=70, temp=37, supplementalOxygen=False,
              consciousness='A', spo2Scale=1, age=55, isPregnant=False)

class ClinicalReferenceTests(unittest.TestCase):
    def test_news_all_seven_parameters_and_eligibility(self):
        self.assertEqual(news(NORMAL)['score'], 0)
        self.assertEqual(len(news(NORMAL)['breakdown']), 7)
        for key in NORMAL:
            data = {k: v for k, v in NORMAL.items() if k != key}
            self.assertIsNone(news(data)['score'], key)
        for changes in ({'age': 15}, {'isPregnant': True}, {'supplementalOxygen': 'false'}, {'temp': '98 bananas'}, {'spo2': float('nan')}, {'spo2Scale': True}):
            self.assertIsNone(news({**NORMAL, **changes})['score'])

    def test_news_chart_boundaries(self):
        cases = {'rr': [(8,3),(9,1),(11,1),(12,0),(20,0),(21,2),(24,2),(25,3)],
                 'spo2': [(91,3),(92,2),(93,2),(94,1),(95,1),(96,0)],
                 'bp': [(90,3),(91,2),(100,2),(101,1),(110,1),(111,0),(219,0),(220,3)],
                 'hr': [(40,3),(41,1),(50,1),(51,0),(90,0),(91,1),(110,1),(111,2),(130,2),(131,3)],
                 'temp': [(35,3),(35.1,1),(36,1),(36.1,0),(38,0),(38.1,1),(39,1),(39.1,2)]}
        for key, rows in cases.items():
            for value, expected in rows:
                self.assertEqual(news({**NORMAL, key: value})['score'], expected, (key, value))
        self.assertEqual(news({**NORMAL, 'consciousness': 'C', 'supplementalOxygen': True})['score'], 5)
        self.assertTrue(news({**NORMAL, 'rr': 8})['singleParameterTrigger'])
        self.assertIn('Single parameter', news({**NORMAL, 'rr': 8})['category'])
        self.assertEqual(news({**NORMAL, 'rr':25, 'spo2':93})['category'], 'Medium')
        self.assertEqual(news({**NORMAL, 'rr':25, 'spo2':91, 'supplementalOxygen': True})['category'], 'High')

    def test_scale2_authorization_air_and_oxygen(self):
        base = {**NORMAL, 'spo2Scale':2}
        self.assertIsNone(news(base)['score'])
        base.update(hypercapnicRespiratoryFailure=True, scale2Authorized=True)
        for value, expected in [(83,3),(84,2),(85,2),(86,1),(87,1),(88,0),(92,0),(93,0),(100,0)]:
            self.assertEqual(news({**base,'spo2':value})['score'],expected)
        for value, points in [(88,0),(92,0),(93,1),(94,1),(95,2),(96,2),(97,3),(100,3)]:
            self.assertEqual(news({**base,'spo2':value,'supplementalOxygen':True})['score'],points+2)

    def test_news_units_and_qsofa_uncertainty(self):
        self.assertEqual(news({**NORMAL,'temp':{'value':98.6,'unit':'f'}})['score'],0)
        self.assertEqual(news({**NORMAL,'temp':'98.6 F','rr':'16 breaths/min','spo2':'98%'})['score'],0)
        self.assertIsNone(qsofa({'rr':16,'bp':'120/80'})['score'])
        self.assertEqual(qsofa({'rr':22,'bp':'100/60'}, True)['score'],3)
        self.assertIn('not excluded',qsofa({'rr':16,'bp':'120/80'}, False)['category'])

    def test_pce_published_table_a_four_cohorts(self):
        # 2013 ACC/AHA Appendix A published vignette (rounded to one decimal).
        for sex, population, expected in [('female','white',2.1),('female','black',3.0),('male','white',5.3),('male','black',6.1)]:
            value, _ = pce(55,sex,120,213,50,False,False,False,population,False)
            self.assertAlmostEqual(value,expected,delta=.1)
            mmol, _ = pce(55,sex,120,213/38.67,50/38.67,False,False,False,population,False,'mmol/L')
            self.assertEqual(value,mmol)

    def test_pce_abstains_without_supported_explicit_inputs(self):
        values = [55,'male',120,213,50,False,False,False,'white',False]
        for index in range(len(values)):
            changed=values.copy();changed[index]=None
            self.assertIsNone(pce(*changed)[0],index)
        for age in (39,80):
            self.assertIsNone(pce(age,*values[1:])[0])
        self.assertIsNone(pce(*values[:-2], 'not-applicable', False)[0])
        self.assertIsNone(pce(*values[:-1], True)[0])
        self.assertIsNone(pce(*values, cholesterol_unit='unknown')[0])
        self.assertIsNone(pce(55,'male',120,400,50,False,False,False,'white',False)[0])

    def test_medication_pairs_combinations_alias_and_allergy_evidence(self):
        for new, active in [(['warfarin','ibuprofen'],[]),(['ibuprofen'],['warfarin']),([{'name':'Synthetic combo','ingredients':['warfarin','ibuprofen']}],[])]:
            self.assertIn('bleeding',{c['ruleId'] for c in medication_review(new,active,[])['conflicts']})
        self.assertIn('duplicate',{c['ruleId'] for c in medication_review(['paracetamol'],['acetaminophen'],[])['conflicts']})
        review=medication_review(['amoxicillin'],[],[{'substance':'penicillin','reaction':'rash','severity':'mild'}])
        self.assertIn('rash',review['conflicts'][0]['description'])
        self.assertNotIn('anaphylaxis',review['conflicts'][0]['description'])
        self.assertIsNone(medication_review(['unknown-brand'],[],[])['is_safe'])
        self.assertEqual(medication_review(['unknown-brand'],[],[])['unsupportedIngredients'],['unknown-brand'])
        self.assertEqual(medication_review(['notwarfarin'],['ibuprofen'],[])['conflicts'],[])

    def test_unapproved_models_are_never_unpickled(self):
        old=ModelLoader._instance
        with tempfile.TemporaryDirectory(dir=ROOT/'backend-api'/'.test-tmp') as directory, patch.dict(os.environ,CLINICAL_MODEL_DIR=directory), patch('joblib.load') as unpickle:
            ModelLoader._instance=None
            try:
                loader=ModelLoader()
                self.assertFalse(loader.load_models())
                unpickle.assert_not_called()
                import sklearn
                Path(directory,'release_manifest.json').write_text(json.dumps({'status':'approved','engineVersion':'3.0.0',
                    'sklearnVersion':sklearn.__version__,'clinicalReviewer':'Synthetic reviewer','approvedAt':'2026-10-08',
                    'independentEvaluation':'missing-evidence.json','evaluationScope':'complete-hybrid-pipeline','modelVersion':'synthetic'}),encoding='utf-8')
                self.assertFalse(loader.load_models())
                unpickle.assert_not_called()
                Path(directory,'disease_symptoms.json').write_text('{bad json',encoding='utf-8')
                self.assertFalse(loader.load_models())
                unpickle.assert_not_called()
            finally:
                ModelLoader._instance=old

    def test_ranking_and_findings_trace_no_probability_or_assessment_leak(self):
        loader=ModelLoader(); loader.load_models()
        with patch.object(loader,'disease_symptoms',{'Synthetic':['cough','fever']}),patch.object(loader,'load_models',return_value=False):
            patient={'id':'p','age':55,'sexAtBirth':'male'}
            current={'subjective':'cough and fever','clinicalContext':{'status':'assembled','patientIds':['p'],'laboratories':[
                {'id':'verified','state':'verified','patientId':'p','biomarkers':[{'name':'Test','value':4,'unit':'mg/dL','status':'high'}]},
                {'id':'unreviewed','state':'submitted','patientId':'p','biomarkers':[]}]}}
            row=correlate_diagnostics(patient,[],current)[0]
            self.assertIsNone(row['probability'])
            # Evidence engine v4 weights come from the knowledge base, not the patched rules.
            self.assertGreater(row['rankingScore'],0)
            self.assertTrue({'cough','fever'} <= set(row['evidence']['independentGroups']))
            self.assertGreaterEqual(row['evidence']['ruleGroupCount'], 2)
            self.assertEqual(row['featureWeights'],[])
            self.assertEqual(row['xaiBreakdown']['labEvidence'],[])
            self.assertIn('report verified',row['reviewedLabContext'][0])
            self.assertEqual(row['provenance']['verifiedLabCount'],1)
            self.assertIsNone(correlate_diagnostics(patient,[],{'assessment':'cough'})[0]['rankingScore'])
            self.assertIsNone(correlate_diagnostics(patient,[],{'subjective':'no cough'})[0]['rankingScore'])

    def test_shared_modules_and_gateway_contract_parity(self):
        from services.ai import ai_client
        wrapper=ROOT/'Ai-System'/'services'/'risk_scores.py'
        spec=importlib.util.spec_from_file_location('phase3_remote_scores',wrapper)
        remote=importlib.util.module_from_spec(spec);spec.loader.exec_module(remote)
        self.assertIs(remote.calculate_news2_score, news)
        inputs=({'id':'p'},[],{'subjective':'cough','clinicalContext':{'status':'assembled','laboratories':[]}})
        result=correlate_diagnostics(*inputs)
        with patch.object(ai_client,'_post_json',return_value={'status':'success','contractVersion':3,'correlations':copy.deepcopy(result)}) as send:
            got=ai_client.correlate_diagnostics(*inputs)
            self.assertEqual(send.call_args.args[1],{'patient':inputs[0],'history':inputs[1],'current':inputs[2]})
            self.assertEqual(got[0]['contextHash'],result[0]['contextHash'])
        with patch.object(ai_client,'_post_json',return_value={'score':99,'contractVersion':2}):
            self.assertEqual(ai_client.calculate_news2_score(NORMAL)['score'],0)

    def test_independent_evaluation_partitions_metrics_and_abstention(self):
        data={'dataset':{'source':'Synthetic tests only','independent':True,'trainingEndDate':'2025-12-31','trainingPatientIds':['train'],'trainingSiteIds':['train-site'],'tuningPatientIds':[],'tuningSiteIds':[],'tuningEndDate':'2025-12-31'},
              'cases':[{'patientKey':'test','siteKey':'test-site','indexDate':'2026-01-01','outcomeReviewed':True,'confirmedDiagnosis':'Test','caseType':'missing-input','expectedAbstain':True,'patient':{'age':None}}]}
        from clinical_core.governance import software_identity
        from clinical_core.validation import digest
        report=evaluate_dataset(data,predict=lambda *_:[{'condition':'No ranking','rankingScore':None,'provenance':{'softwareIdentityHash':digest(software_identity())}}])
        self.assertEqual(report['coverage'],0)
        self.assertEqual(report['counts']['abstentions'],1)
        self.assertIn('age:unknown',report['subgroups'])
        self.assertAlmostEqual(report['coverage95CI'][0],0)
        self.assertGreater(report['coverage95CI'][1],.5)
        for field,value in [('patientKey','train'),('siteKey','train-site'),('indexDate','2025-12-31'),('outcomeReviewed',False)]:
            changed=copy.deepcopy(data);changed['cases'][0][field]=value
            with self.assertRaises(ValueError):evaluate_dataset(changed)

class Phase3EndpointTests(unittest.TestCase):
    call=access.Phase1AccessTests.call
    def setUp(self):
        access.Phase1AccessTests.setUp(self)
        self.command={'patientId':'record-a','idempotencyKey':'phase3','soap':{k:'Synthetic reviewed section' for k in ('subjective','objective','assessment','plan')},'finalDiagnosis':'Synthetic',
                      'medications':[{'name':'ibuprofen','dosage':'200 mg','frequency':'daily','duration':'1 day'}]}
    def approve(self):
        report=self.call('doctor-a','post','/ai/medication-check',json={'patientId':'record-a','new_medications':self.command['medications']}).json
        self.command['medicationReview']={'fingerprint':report['fingerprint'],'coverageAcknowledged':True,'unknownAllergiesAcknowledged':True,
              'overrideConflictIds':[c['id'] for c in report['conflicts']],'reason':'Synthetic clinical review rationale'}
        return report

    def test_signing_blocks_missing_stale_and_unacknowledged_reviews(self):
        self.assertEqual(self.call('doctor-a','post','/consultations/complete',json=self.command).status_code,409)
        report=self.approve()
        self.command['medicationReview']['coverageAcknowledged']=False
        self.assertEqual(self.call('doctor-a','post','/consultations/complete',json=self.command).status_code,422)
        self.command['medicationReview']['coverageAcknowledged']=True
        self.db.data['patients']['record-a']['allergies']=['ibuprofen']
        self.assertEqual(self.call('doctor-a','post','/consultations/complete',json=self.command).status_code,409)
        self.assertNotIn('orders',self.db.data)
        report=self.approve()
        self.command['medicationReview']['overrideConflictIds']=[]
        self.assertEqual(self.call('doctor-a','post','/consultations/complete',json=self.command).status_code,422)
        self.approve()
        self.assertEqual(self.call('doctor-a','post','/consultations/complete',json=self.command).status_code,200)
        self.assertEqual(len(self.db.data['prescribing_reviews']),1)
        signed = next(row for row in self.db.data['consultations'].values() if row.get('status') == 'Finalized')
        self.assertEqual(signed['clinicalSnapshot']['allergies'],['ibuprofen'])
        self.assertEqual(signed['clinicalSnapshotReviewedBy'],'doctor-a')
        self.db.data['patients']['record-a']['allergies']=[]
        self.assertEqual(signed['clinicalSnapshot']['allergies'],['ibuprofen'])

    def test_medication_context_uses_ledger_and_direct_routes_cannot_prescribe(self):
        self.db.data['patients']['record-a']['allergies']='penicillin, ibuprofen'
        self.db.data['medications']={'old':{'patientId':'record-a','status':'Active','name':'warfarin','dosage':'1 mg'}}
        report=self.approve()
        self.assertTrue(report['conflicts'])
        self.assertIn('allergy', {c['ruleId'] for c in report['conflicts']})
        self.assertEqual(self.call('doctor-a','post','/cds-services/patient-view',json={'patientId':'record-a'}).status_code,200)
        self.assertEqual(self.call('doctor-a','post','/medications',json={'patientId':'record-a','name':'Test'}).status_code,409)
        for payload in ({'patientId':'record-a','type':'prescription','details':'Test'}, {'patientId':'record-a','type':'Other','details':'Test','medications':self.command['medications']}):
            self.assertEqual(self.call('doctor-a','post','/orders',json=payload).status_code,400)
        self.assertEqual(self.call('doctor-a','put','/medications/old',json={'dosage':'2 mg'}).status_code,400)
        self.assertEqual(self.call('doctor-a','put','/medications/old',json={'status':'Discontinued','reason':'Synthetic reconciliation','expectedRevision':0}).status_code,200)
        self.assertEqual(self.call('doctor-a','post','/consultations/complete',json=self.command).status_code,409)

    def test_authorized_context_ignores_client_demographics_labs_and_unsigned_history(self):
        from services.clinical_context import assemble_context
        self.db.data['consultations']['a']['status']='Finalized'
        self.db.data['laboratory']={'a':{'patientId':'record-a','state':'verified','biomarkers':[]},'b':{'patientId':'record-a','state':'submitted','biomarkers':[]},'c':{'patientId':'record-b','state':'verified','biomarkers':[]}}
        patient,history,current=assemble_context(self.db,'record-a',{'subjective':'cough','clinicalContext':{'laboratories':['spoof']},'completionCommand':{'private':'omit'}})
        self.assertIsNone(patient['age'])
        self.assertEqual([h['id'] for h in history],['a'])
        self.assertEqual([l['id'] for l in current['clinicalContext']['laboratories']],['a'])
        self.assertNotIn('completionCommand',current)

    def test_feedback_binds_stored_prediction_and_review_never_trains(self):
        row={'condition':'Consider: Synthetic','predictionId':'prediction','contextHash':'trusted-context','provenance':{'engineVersion':'3.0.0','modelVersion':None}}
        self.db.data['tasks']['a']['result']=[row]
        data={'patientId':'record-a','condition':row['condition'],'action':'accepted','metadata':{'taskId':'a','predictionId':'prediction','engineVersion':'spoof','contextHash':'spoof'}}
        result=self.call('doctor-a','post','/ai/feedback',json=data)
        self.assertEqual(result.status_code,201,result.json)
        key=result.json['id'];stored=self.db.data['ai_feedback_logs'][key]
        self.assertEqual(stored['contextHash'],'trusted-context')
        payload={'outcome':'Synthetic reviewed outcome','reason':'Synthetic outcome review rationale','expectedReviewStatus':'pending-clinician-review'}
        self.assertEqual(self.call('hcw','post',f'/ai/feedback/{key}/review',json=payload).status_code,403)
        self.assertEqual(self.call('doctor-b','post',f'/ai/feedback/{key}/review',json=payload).status_code,200)
        self.assertFalse(stored['trainingEligible'])
        self.assertEqual(self.call('doctor-b','post',f'/ai/feedback/{key}/review',json=payload).status_code,409)
        self.assertEqual(self.call('doctor-b','post','/ai/feedback',json=data).status_code,403)
        data['metadata']['predictionId']='spoof'
        self.assertEqual(self.call('doctor-a','post','/ai/feedback',json=data).status_code,400)

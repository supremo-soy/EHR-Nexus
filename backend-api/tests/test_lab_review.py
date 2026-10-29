"""Revisionless legacy review, explicit assignment and conflict protections."""
import unittest
import test_phase1_access as fixtures


class LabReviewTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.Phase1AccessTests();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.db=self.fixture.db
        self.db.data['laboratory']={'old':{'test':'Synthetic legacy report','patient':'Pending Assignment','biomarkers':[]}}
        self.body={'expectedRevision':0,'state':'verified','patientId':'record-a',
                   'biomarkers':[{'name':'Synthetic test','value':'8','unit':'mg/L','referenceRange':'1-10'}]}
    def call(self,actor,method,path,**kwargs):return self.fixture.call(actor,method,path,**kwargs)
    def review(self,body=None,actor='doctor-a'):return self.call(actor,'post','/laboratory/old/review',json=self.body if body is None else body)

    def test_view_exposes_zero_revision_and_explicit_assignment_verifies(self):
        self.assertEqual(self.call('doctor-a','get','/laboratory').json[0]['revision'],0)
        self.assertEqual(self.call('doctor-a','get','/laboratory/old').json['lab']['revision'],0)
        response=self.review();self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(response.json['lab']['patientId'],'record-a')
        self.assertEqual(response.json['lab']['state'],'verified')
        self.assertEqual(response.json['revision'],1)
        self.assertNotEqual(response.json['lab']['patient'],'Pending Assignment')

    def test_null_revision_and_real_conflict(self):
        self.db.data['laboratory']['old'].update(revision=None,patientId='record-a')
        self.assertEqual(self.call('doctor-a','get','/laboratory/old').json['lab']['revision'],0)
        self.db.data['laboratory']['old']['revision']=1
        response=self.review();self.assertEqual(response.status_code,409)
        self.assertNotIn('reviewedBy',self.db.data['laboratory']['old'])

    def test_assignment_empty_results_and_empty_values_cannot_verify(self):
        body={**self.body};body.pop('patientId')
        self.assertEqual(self.review(body).status_code,400)
        self.assertEqual(self.review({**self.body,'biomarkers':[]}).status_code,400)
        self.assertEqual(self.review({**self.body,'biomarkers':[{'name':'Test','value':''}]}).status_code,400)
        self.assertNotIn('state',self.db.data['laboratory']['old'])

    def test_assigned_patient_cannot_be_replaced_and_mismatched_order_is_blocked(self):
        self.db.data['laboratory']['old']['patientId']='record-b'
        self.assertEqual(self.review().status_code,409)
        self.db.data['laboratory']['old'].update(patientId='record-a',orderId='wrong')
        self.db.data.setdefault('orders',{})['wrong']={'patientId':'record-b','status':'submitted'}
        self.assertEqual(self.review().status_code,409)

    def test_patient_access_and_role_limits(self):
        self.assertEqual(self.review(actor='patient-a').status_code,403)
        self.assertEqual(self.call('patient-a','get','/laboratory/old').status_code,403)
        self.db.data['laboratory']['old']['patientId']='record-a'
        self.assertEqual(self.call('patient-a','get','/laboratory/old').status_code,200)
        self.assertEqual(self.call('patient-b','get','/laboratory/old').status_code,403)
        self.assertEqual(self.call('doctor-a','get','/laboratory/missing').status_code,404)

    def test_verified_results_stay_immutable_and_cancelled_order_is_not_completed(self):
        self.db.data.setdefault('orders',{})['cancelled']={'patientId':'record-a','status':'cancelled','resultId':'old'}
        self.db.data['laboratory']['old']['orderId']='cancelled'
        response=self.review();self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(self.db.data['orders']['cancelled']['status'],'cancelled')
        self.assertEqual(self.review({**self.body,'expectedRevision':1}).status_code,409)

    def test_invalid_revision_types_and_legacy_collection_read_only(self):
        for value in (None,True,-1,'0'):
            self.assertEqual(self.review({**self.body,'expectedRevision':value}).status_code,400)
        self.db.data['laboratories']={'source':{'patient_id':'record-a','biomarkers':[]}}
        response=self.call('doctor-a','get','/laboratory/legacy:source')
        self.assertEqual(response.json['lab']['sourceCollection'],'laboratories')
        self.assertEqual(self.call('doctor-a','post','/laboratory/legacy:source/review',json=self.body).status_code,404)


if __name__=='__main__':unittest.main()

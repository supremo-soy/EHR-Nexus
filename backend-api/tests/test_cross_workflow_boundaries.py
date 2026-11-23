import copy
import unittest
import test_phase1_access as fixtures


class ClinicalWriteBoundaryTests(unittest.TestCase):
    setUp = fixtures.Phase1AccessTests.setUp
    call = fixtures.Phase1AccessTests.call

    def test_legacy_profile_cannot_bypass_any_role_specific_write_contract(self):
        for actor in ('patient-a','doctor-a','secretary','admin'):
            self.call(actor,'get','/profile')
        before_users=copy.deepcopy(self.db.data['users'])
        before_patients=copy.deepcopy(self.db.data['patients'])
        for actor,body in [('patient-a',{'allergies':[],'allergyStatus':'none-known','chronicConditions':[]}),
                           ('patient-a',{'dob':'2000-01-01'}),('doctor-a',{'signatureUrl':'data:image/png;base64,invalid'}),
                           ('doctor-a',{'affiliations':[{'name':'Synthetic','startTime':'17:00','endTime':'09:00'}]}),
                           ('secretary',{'license':'forged'}),('admin',{'specialty':'forged'}),('doctor-a',{'name':'stale name'})]:
            self.assertEqual(self.call(actor,'post','/profile',json=body).status_code,409)
        self.assertEqual(before_users,self.db.data['users'])
        self.assertEqual(before_patients,self.db.data['patients'])
        self.assertEqual(self.call('patient-a','post','/profile',json=[]).status_code,400)

    def test_admin_merge_cannot_replace_clinical_values_or_their_aliases(self):
        self.db.data['patients']['merge-source']={'name':'Synthetic duplicate','status':'Active'}
        self.db.data['patients']['record-a'].update(allergies=['Synthetic allergy'],allergyStatus='known',chronicConditions=['Synthetic condition'],bloodType='O+')
        before=copy.deepcopy(self.db.data['patients'])
        for changes in ({'allergies':[],'allergyStatus':'none-known'}, {'chronicDiseases':[]}, {'bloodType':'AB+'}):
            result=self.call('admin','post','/patients/merge-source/merge/record-a',json={'reason':'Synthetic identity review','expectedSourceVersion':self.call('admin','get','/patients/merge-source').json['version'],'expectedTargetVersion':self.call('admin','get','/patients/record-a').json['version'],'reviewedPatient':changes})
            self.assertEqual(result.status_code,403,result.json)
            self.assertEqual(before,self.db.data['patients'])
        self.assertFalse(self.db.data.get('patient_merge_reviews'))

    def test_demographic_merge_preserves_clinical_records_and_doctor_edits_still_work(self):
        self.db.data['patients']['merge-source']={'name':'Synthetic duplicate','status':'Active'}
        self.db.data['patients']['record-a'].update(allergies=['Synthetic allergy'],allergyStatus='known')
        result=self.call('admin','post','/patients/merge-source/merge/record-a',json={'reason':'Synthetic identity review','expectedSourceVersion':self.call('admin','get','/patients/merge-source').json['version'],'expectedTargetVersion':self.call('admin','get','/patients/record-a').json['version'],'reviewedPatient':{'contactNumber':'0917 000 0789'}})
        self.assertEqual(result.status_code,200,result.json)
        self.assertEqual(self.db.data['patients']['record-a']['allergies'],['Synthetic allergy'])
        self.assertEqual(self.db.data['patients']['record-a']['contactNumber'],'0917 000 0789')
        version=self.call('doctor-a','get','/patients/record-a').json['version']
        result=self.call('doctor-a','put','/patients/record-a',json={'allergies':['Doctor reviewed allergy'],'expectedVersion':version})
        self.assertEqual(result.status_code,200,result.json)

    def test_merge_rejects_stale_source_target_and_missing_versions(self):
        self.db.data['patients']['merge-source']={'name':'Synthetic duplicate','status':'Active'}
        source=self.call('admin','get','/patients/merge-source').json
        target=self.call('admin','get','/patients/record-a').json
        payload={'reason':'Reviewed duplicate','expectedSourceVersion':source['version'],
                 'expectedTargetVersion':target['version'],'reviewedPatient':{'contactNumber':'1111111111'}}
        self.assertEqual(self.call('doctor-a','put','/patients/record-a',json={'contactNumber':'2222222222','expectedVersion':target['version']}).status_code,200)
        self.assertEqual(self.call('admin','post','/patients/merge-source/merge/record-a',json=payload).status_code,409)
        self.assertEqual(self.db.data['patients']['record-a']['contactNumber'],'2222222222')
        payload['expectedTargetVersion']=self.call('admin','get','/patients/record-a').json['version']
        self.db.data['patients']['merge-source']['contactNumber']='3333333333'
        self.assertEqual(self.call('admin','post','/patients/merge-source/merge/record-a',json=payload).status_code,409)
        payload.pop('expectedSourceVersion')
        self.assertEqual(self.call('admin','post','/patients/merge-source/merge/record-a',json=payload).status_code,409)
        self.assertNotIn('mergedInto',self.db.data['patients']['merge-source'])
        payload['expectedSourceVersion']=self.call('admin','get','/patients/merge-source').json['version']
        self.assertEqual(self.call('admin','post','/patients/merge-source/merge/record-a',json=payload).status_code,200)

    def merge_payload(self, source='merge-source'):
        return {'reason':'Synthetic reviewed duplicate',
                'expectedSourceVersion':self.call('admin','get','/patients/'+source).json['version'],
                'expectedTargetVersion':self.call('admin','get','/patients/record-a').json['version'],
                'reviewedPatient':{}}

    def test_merge_cannot_hide_source_allergy_from_prescribing(self):
        from services.prescribing import build_review
        self.db.data['patients']['merge-source']={'name':'Synthetic duplicate','allergies':['penicillin'],'allergyStatus':'known'}
        self.db.data['patients']['record-a'].update(allergies=[],allergyStatus='none-known')
        proposed=[{'name':'amoxicillin','ingredients':['amoxicillin']}]
        before=copy.deepcopy(self.db.data['patients'])
        response=self.call('admin','post','/patients/merge-source/merge/record-a',json=self.merge_payload())
        self.assertEqual(response.status_code,409,response.json)
        self.assertEqual(self.db.data['patients'],before)
        self.assertFalse(self.db.data.get('patient_merge_reviews'))
        self.assertEqual(len(build_review(self.db,'merge-source',proposed)[0]['conflicts']),1)
        version=self.call('doctor-a','get','/patients/record-a').json['version']
        result=self.call('doctor-a','put','/patients/record-a',json={'allergies':['penicillin'],'allergyStatus':'known','expectedVersion':version})
        self.assertEqual(result.status_code,200,result.json)
        result=self.call('admin','post','/patients/merge-source/merge/record-a',json=self.merge_payload())
        self.assertEqual(result.status_code,200,result.json)
        self.assertEqual(len(build_review(self.db,'merge-source',proposed)[0]['conflicts']),1)

    def test_merge_blocks_other_unreconciled_clinical_facts_and_legacy_aliases(self):
        self.db.data['patients']['merge-source']={'name':'Synthetic duplicate'}
        for clinical in ({'chronicDiseases':['Synthetic condition']}, {'bloodType':'O+'},
                         {'isPregnant':True}, {'sexAtBirth':'female'},
                         {'allergyDetails':[{'substance':'penicillin','reaction':'Synthetic reaction','severity':'severe'}]}):
            with self.subTest(clinical=clinical):
                self.db.data['patients']['merge-source']={'name':'Synthetic duplicate',**clinical}
                before=copy.deepcopy(self.db.data['patients'])
                result=self.call('admin','post','/patients/merge-source/merge/record-a',json=self.merge_payload())
                self.assertEqual(result.status_code,409,result.json)
                self.assertEqual(self.db.data['patients'],before)

    def test_matching_clinical_lists_do_not_depend_on_order(self):
        self.db.data['patients']['merge-source']={'name':'Synthetic duplicate','allergies':['Synthetic B','Synthetic A'],'allergyStatus':'known'}
        self.db.data['patients']['record-a'].update(allergies=['Synthetic A','Synthetic B'],allergyStatus='known')
        response=self.call('admin','post','/patients/merge-source/merge/record-a',json=self.merge_payload())
        self.assertEqual(response.status_code,200,response.json)

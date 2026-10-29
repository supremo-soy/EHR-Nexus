import base64
import copy
from io import BytesIO
import unittest
from PIL import Image
from test_phase1_access import Phase1AccessTests

class DoctorSettingsTests(unittest.TestCase):
    setUp = Phase1AccessTests.setUp
    call = Phase1AccessTests.call
    def details(self, actor='doctor-a'):
        result = self.call(actor, 'get', '/profile/doctor-details')
        self.assertEqual(result.status_code, 200, result.json)
        return result.json
    def save(self, **changes):
        return self.call('doctor-a','put','/profile/doctor-details',json={'expectedVersion':self.details()['version'],**changes})
    def test_only_doctors_can_access_own_professional_details(self):
        self.db.data['users']['doctor-a'].update(specialty='Recorded specialty',license='Recorded license')
        view=self.details()
        self.assertEqual(view['specialty'],'Recorded specialty')
        self.assertNotIn('doctor-a',str(view))
        self.assertNotIn('email',view)
        for actor in ('patient-a','secretary','admin','hcw'):
            self.assertEqual(self.call(actor,'get','/profile/doctor-details').status_code,403)
            self.assertEqual(self.call(actor,'put','/profile/doctor-details',json={}).status_code,403)
    def test_patch_preserves_other_account_fields_and_doctors(self):
        original=copy.deepcopy(self.db.data['users']['doctor-b'])
        self.db.data['users']['doctor-a'].update(name='Saved name',photoDataUrl='existing',preferences={'theme':'dark'},signatureUrl='existing signature')
        result=self.save(specialty='New specialty',license='New license',extension='x204',prcNumber='Recorded PRC',ptrNumber='Recorded PTR')
        self.assertEqual(result.status_code,200,result.json)
        row=self.db.data['users']['doctor-a']
        for key,value in {'name':'Saved name','photoDataUrl':'existing','signatureUrl':'existing signature'}.items(): self.assertEqual(row[key],value)
        self.assertEqual(row['preferences'],{'theme':'dark'})
        self.assertEqual(self.db.data['users']['doctor-b'],original)
    def test_stale_version_rejects_overwrite_but_account_edits_do_not_invalidate_it(self):
        token=self.details()['version']
        self.db.data['users']['doctor-a']['phone']='Updated contact'
        good=self.call('doctor-a','put','/profile/doctor-details',json={'expectedVersion':token,'specialty':'First specialty'})
        self.assertEqual(good.status_code,200,good.json)
        stale=self.call('doctor-a','put','/profile/doctor-details',json={'expectedVersion':token,'specialty':'Lost edit'})
        self.assertEqual(stale.status_code,409)
        self.assertEqual(self.db.data['users']['doctor-a']['specialty'],'First specialty')
    def test_signature_is_validated_and_reencoded_without_metadata(self):
        out=BytesIO(); Image.new('RGBA',(100,30),(0,0,0,255)).save(out,format='PNG')
        result=self.save(signatureUrl='data:image/png;base64,'+base64.b64encode(out.getvalue()).decode())
        self.assertEqual(result.status_code,200,result.json)
        self.assertTrue(result.json['details']['signatureUrl'].startswith('data:image/png;base64,'))
        for value in ('https://example.test/signature.png','data:image/svg+xml;base64,AAAA','data:image/png;base64,AAAA'):
            self.assertEqual(self.save(signatureUrl=value).status_code,400)
    def test_affiliations_validate_names_types_and_optional_same_day_hours(self):
        good=self.save(affiliations=[{'name':'Sample clinic','type':'Clinic','startTime':'','endTime':''},{'name':'Sample hospital','type':'Hospital','startTime':'09:00','endTime':'17:00','id':123}])
        self.assertEqual(good.status_code,200,good.json)
        for row in ({'name':''},{'name':'Clinic','type':'Other'},{'name':'Clinic','startTime':'17:00','endTime':'09:00'},{'name':'Clinic','startTime':'09:00'}, {'name':'Clinic','startTime':None,'endTime':None}):
            before=copy.deepcopy(self.db.data)
            self.assertEqual(self.save(affiliations=[row]).status_code,400)
            self.assertEqual(self.db.data,before)
    def test_unknown_account_identity_fields_cannot_be_written(self):
        for patch in ({'uid':'doctor-b'},{'name':'Changed name'},{'role':'Administrator'},{'email':'other@example.test'},{'photoDataUrl':'fake'}):
            self.assertEqual(self.save(**patch).status_code,400)
    def test_missing_values_stay_empty_and_fields_are_bounded(self):
        self.assertEqual(self.details()['license'],'')
        self.assertEqual(self.details()['extension'],'')
        self.assertEqual(self.save(specialty='x'*151).status_code,400)

if __name__=='__main__': unittest.main()

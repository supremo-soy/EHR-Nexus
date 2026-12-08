import unittest
import test_phase1_access as fixtures


class VisitIntakeTests(unittest.TestCase):
    def test_scoped_versioned_handoff(self):
        fixture = fixtures.Phase1AccessTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        booking = fixture.db.data['appointments']['a']
        booking.update(status='confirmed', doctorId='doctor-a', clinicName='General Clinic')
        fixture.db.data['users']['secretary']['name'] = 'Synthetic Secretary'
        path = '/appointments/a/intake'
        def save(revision):
            return fixture.call('secretary','put',path,json={'revision':revision,'values':{'hr':'72', 'measuredBy':'Client-supplied name'}})
        invalid = fixture.call('secretary','put',path,json={'revision':0,'values':{'bp':'999/999'}})
        self.assertEqual(invalid.status_code,400)
        result = save(0)
        self.assertEqual(result.status_code,200,result.json)
        intake = fixture.call('doctor-a','get',path).json['data']
        self.assertEqual((intake['patientId'], intake['appointmentId']), ('record-a','a'))
        self.assertEqual(save(0).status_code,409)
        self.assertEqual(fixture.call('doctor-a','get',path).json['data']['values'],{'hr':'72', 'measuredBy':'Synthetic Secretary'})
        # A second secretary who saves the intake is shown as the one who measured it.
        fixture.db.data['users']['secretary-2'] = {**fixture.db.data['users']['secretary'], 'name': 'Second Secretary'}
        self.assertEqual(fixture.call('secretary-2','get',path).json['data']['measuringSecretary'],'Second Secretary')
        edited = fixture.call('secretary-2','put',path,json={'revision':1,'values':{'hr':'80'}})
        self.assertEqual(edited.status_code,200,edited.json)
        stored = fixture.call('doctor-a','get',path).json['data']
        self.assertEqual((stored['values']['measuredBy'], stored['recorder']), ('Second Secretary', 'Synthetic Secretary'))
        self.assertEqual(fixture.call('doctor-b','get',path).status_code,403)
        self.assertEqual(fixture.call('patient-a','get',path).status_code,403)
        fixture.db.data['appointments']['a']['status']='completed'
        self.assertEqual(save(2).status_code,409)
        fixture.db.data['appointments']['a']['clinicName']='Another clinic'
        self.assertEqual(fixture.call('secretary','get',path).status_code,403)

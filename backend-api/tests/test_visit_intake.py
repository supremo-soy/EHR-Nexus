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
            return fixture.call('secretary','put',path,json={'revision':revision,'values':{'hr':'72', 'measuredBy':'Client-supplied name', 'measuredAt':'2020-01-01T08:00'}})
        invalid = fixture.call('secretary','put',path,json={'revision':0,'values':{'bp':'999/999'}})
        self.assertEqual(invalid.status_code,400)
        result = save(0)
        self.assertEqual(result.status_code,200,result.json)
        intake = fixture.call('doctor-a','get',path).json['data']
        self.assertEqual((intake['patientId'], intake['appointmentId']), ('record-a','a'))
        self.assertEqual(save(0).status_code,409)
        saved = fixture.call('doctor-a','get',path).json['data']['values']
        # The server stamps the measurement time in clinic time; a typed time (2020 here) is ignored.
        from datetime import datetime
        from services.clinical_contract import CLINIC_TZ
        stamped = saved.pop('measuredAt')
        self.assertEqual(saved,{'hr':'72', 'measuredBy':'Synthetic Secretary'})
        self.assertTrue(stamped.startswith(datetime.now(CLINIC_TZ).date().isoformat()))
        # A second secretary who saves the intake is shown as the one who measured it.
        fixture.db.data['users']['secretary-2'] = {**fixture.db.data['users']['secretary'], 'name': 'Second Secretary'}
        self.assertEqual(fixture.call('secretary-2','get',path).json['data']['measuringSecretary'],'Second Secretary')
        edited = fixture.call('secretary-2','put',path,json={'revision':1,'values':{'hr':'80'}})
        self.assertEqual(edited.status_code,200,edited.json)
        stored = fixture.call('doctor-a','get',path).json['data']
        self.assertEqual((stored['values']['measuredBy'], stored['recorder']), ('Second Secretary', 'Synthetic Secretary'))
        # Adding only the reported background keeps the time the vitals were measured.
        fixture.db.data['appointments/a/intake']['current']['values']['measuredAt'] = '2026-12-14T08:00'
        background = fixture.call('secretary-2','put',path,json={'revision':2,'values':{'hr':'80','background':'No known allergies','measuredAt':'2030-01-01T00:00'}})
        self.assertEqual(background.status_code,200,background.json)
        self.assertEqual(fixture.call('doctor-a','get',path).json['data']['values']['measuredAt'],'2026-12-14T08:00')
        self.assertEqual(fixture.call('doctor-b','get',path).status_code,403)
        self.assertEqual(fixture.call('patient-a','get',path).status_code,403)
        fixture.db.data['appointments']['a']['status']='completed'
        self.assertEqual(save(2).status_code,409)
        fixture.db.data['appointments']['a']['clinicName']='Another clinic'
        self.assertEqual(fixture.call('secretary','get',path).status_code,403)

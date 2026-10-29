"""Doctor native workflow contracts on the existing isolated in-memory Flask fixture."""
import hashlib
import json
from pathlib import Path
import unittest
import test_phase1_access as fixture

class AndroidDoctorWorkflows(unittest.TestCase):
    setUp=fixture.Phase1AccessTests.setUp
    call=fixture.Phase1AccessTests.call

    def command(self):
        return json.loads((Path(__file__).resolve().parents[2]/'security-tests/fixtures/android-doctor-booking-contract.json').read_text())['command']

    def book(self):
        response=self.call('doctor-a','post','/appointments/',json=self.command())
        self.assertEqual(response.status_code,201,response.json)
        return response.json['appointment']

    def test_native_command_replays_one_exact_booking_and_no_internal_hash(self):
        first=self.book();second=self.book()
        expected='doctor-booking-'+hashlib.sha256(('doctor-a:'+self.command()['idempotencyKey']).encode()).hexdigest()
        self.assertEqual(first['id'],expected);self.assertEqual(first['id'],second['id'])
        self.assertEqual(sum(key.startswith('doctor-booking-') for key in self.db.data['appointments']),1)
        self.assertNotIn('creationCommandHash',first)
        self.assertNotIn('creationCommandHash',self.call('doctor-a','get','/appointments/'+expected).json['appointment'])

    def test_replay_after_cancellation_does_not_rebook_the_freed_interval(self):
        first=self.book()
        response=self.call('doctor-a','put','/appointments/'+first['id'],json={'status':'cancelled','expectedRevision':first['revision']})
        self.assertEqual(response.status_code,200,response.json)
        replay=self.book();self.assertEqual(replay['status'],'cancelled');self.assertEqual(replay['revision'],2)

    def test_same_key_changed_inputs_conflicts_and_other_doctor_has_separate_identity(self):
        first=self.book();changed={**self.command(),'reason':'Changed input'}
        response=self.call('doctor-a','post','/appointments/',json=changed)
        self.assertEqual(response.status_code,409,response.json)
        self.assertEqual(self.db.data['appointments'][first['id']]['reason'],self.command()['reason'])
        other=self.call('doctor-b','post','/appointments/',json={**self.command(),'doctorId':'doctor-b'})
        self.assertEqual(other.status_code,201,other.json);self.assertNotEqual(other.json['appointment']['id'],first['id'])

    def test_booking_detail_is_scoped_to_assignment_or_own_patient_record(self):
        first=self.book();path='/appointments/'+first['id']
        for actor,expected in [('doctor-a',200),('doctor-b',403),('patient-a',200),('patient-b',403)]:
            self.assertEqual(self.call(actor,'get',path).status_code,expected,actor)
        legacy=self.call('doctor-a','get','/appointments/a')
        self.assertEqual(legacy.status_code,200);self.assertEqual(legacy.json['appointment']['revision'],0)
        patient=self.call('doctor-a','get','/patients/record-a')
        self.assertEqual(patient.json['status'],'Active');self.assertNotIn('status',self.db.data['patients']['record-a'])

    def test_invalid_command_cannot_write_and_patient_cannot_use_doctor_command_key(self):
        before=len(self.db.data['appointments'])
        for command in ({**self.command(),'durationMinutes':0},{**self.command(),'idempotencyKey':'../bad'}):
            self.assertEqual(self.call('doctor-a','post','/appointments/',json=command).status_code,400)
        self.assertEqual(self.call('patient-a','post','/appointments/',json=self.command()).status_code,403)
        self.assertEqual(len(self.db.data['appointments']),before)

    def test_patient_order_filter_retains_doctor_assignment_and_cannot_change_patient_scope(self):
        self.db.data['orders']={
            'own':{'patientId':'record-a','doctorId':'doctor-a'},'unassigned':{'patientId':'record-a'},
            'other-doctor':{'patientId':'record-a','doctorId':'doctor-b'},'other-patient':{'patientId':'record-b','doctorId':'doctor-a'}}
        response=self.call('doctor-a','get','/orders?paging=cursor&pageSize=50&patientId=record-a')
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual({row['id'] for row in response.json['items']},{'own','unassigned'})
        self.assertEqual(self.call('patient-a','get','/orders?paging=cursor&patientId=record-b').status_code,403)

    def test_payment_attached_booking_still_rejects_cancellation_without_reconciliation(self):
        first=self.book();row=self.db.data['appointments'][first['id']]
        row.update(paymentVersion=1,paymentStatus='paid',checkoutAttemptId='synthetic-checkout',status='confirmed')
        response=self.call('doctor-a','put','/appointments/'+first['id'],json={'status':'cancelled','expectedRevision':1})
        self.assertEqual(response.status_code,409,response.json)
        self.assertEqual(self.db.data['appointments'][first['id']]['status'],'confirmed')
        self.assertEqual(self.db.data['appointments'][first['id']]['revision'],1)

    def test_dashboard_alerts_preserve_explicit_patient_and_resource_references(self):
        from services.dashboard_metrics import metrics
        result=metrics([{'id':'record-a','name':'Synthetic A'}],[],[],
            [{'id':'document-a','patientId':'record-a','state':'submitted'}],
            [{'id':'order-a','patientId':'record-a','doctorId':'doctor-a','status':'pending'}],{'uid':'doctor-a','role':'Doctor'})
        self.assertEqual({(row['patientId'],row['resourceKind'],row['resourceId']) for row in result['alerts']},
                         {('record-a','document','document-a'),('record-a','order','order-a')})

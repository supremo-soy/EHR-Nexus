"""The EHR Nexus administrator opens one clinic: profile, subscription, payments and its accounts. Synthetic only."""
import unittest
from datetime import datetime, timezone
import test_clinic_admin as clinic_admin


class AdminClinicDetailTests(clinic_admin.ClinicAdminCase):
    def test_one_clinic_shows_its_profile_subscription_payments_and_accounts_by_role(self):
        key, admin = self.clinic()
        doctor, _ = self.doctor(admin)
        name = clinic_admin.APPLICATION['clinicName']
        self.db.data['users'].update({'patient-here': {'role': 'Patient', 'name': 'Here Patient', 'email': 'here@example.test'},
                                      'patient-elsewhere': {'role': 'Patient', 'name': 'Elsewhere Patient'}})
        self.db.data['patients'].update({'here': {'clinicId': key, 'clinicName': name, 'uid': 'patient-here', 'name': 'Here Patient', 'allergies': 'Synthetic'},
                                         'elsewhere': {'clinicName': 'Other Clinic', 'uid': 'patient-elsewhere', 'name': 'Elsewhere Patient'}})
        paid = datetime(2026, 12, 1, tzinfo=timezone.utc)
        self.db.data.setdefault('subscription_payments', {})['pay_synthetic'] = {
            'clinicId': key, 'clinicName': name, 'plan': 'basic', 'interval': 'monthly', 'amountMinor': 99900, 'currency': 'PHP',
            'paidAt': paid.isoformat(), 'periodEnd': paid.isoformat(), 'mode': 'sandbox'}
        result = self.call('admin', 'get', f'/admin/clinics/{key}')
        self.assertEqual(result.status_code, 200, result.json)
        data = result.json['data']
        self.assertEqual(data['clinic']['name'], name)
        self.assertTrue(data['clinic']['registeredAt'])
        self.assertEqual(data['clinic']['clinicAdmin']['state'], 'active')
        self.assertEqual(data['subscription']['clinicId'], key)
        self.assertEqual([row['id'] for row in data['payments']], ['pay_synthetic'])
        roles = {row['id']: row['role'] for row in data['accounts']}
        self.assertEqual((roles[doctor], roles[admin], roles['patient-here']), ('Doctor', 'ClinicAdmin', 'Patient'))
        self.assertNotIn('patient-elsewhere', roles)
        # Account details only: no patient record or clinical field reaches the administrator.
        self.assertNotIn('allergies', str(data['accounts']))
        receipt = self.call('admin', 'get', '/admin/subscription-payments/pay_synthetic/receipt')
        self.assertEqual((receipt.status_code, receipt.mimetype), (200, 'application/pdf'))

    def test_only_the_administrator_can_open_a_clinic(self):
        key, admin = self.clinic()
        self.assertEqual(self.call(admin, 'get', f'/admin/clinics/{key}').status_code, 403)
        self.assertEqual(self.call(admin, 'get', '/admin/subscription-payments/pay_x/receipt').status_code, 403)
        self.assertEqual(self.call('admin', 'get', '/admin/clinics/' + 'a' * 64).status_code, 404)


if __name__ == '__main__':
    unittest.main()

"""Recovery privacy, email rendering and bounded delivery; no real mail or users."""
import unittest
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch
import test_phase1_access as fixtures
from services import password_recovery as recovery


class PasswordRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.Phase1AccessTests(); self.fixture.setUp(); self.addCleanup(self.fixture.doCleanups)
        self.db=self.fixture.db
        self.config={'sender':'sender@example.test','host':'smtp.example.test','port':465}
        for manager in [patch.object(recovery,'atomic',side_effect=fixtures.memory_atomic),
                        patch.object(recovery.invitation_mail,'configuration',return_value=self.config)]:
            manager.start(); self.addCleanup(manager.stop)

    def request(self, email='person@example.test', **extra):
        return self.fixture.client.post('/api/v1/auth/password-reset',json={'email':email,**extra})

    def test_public_reply_contains_no_account_or_delivery_result_and_lookup_is_deferred(self):
        with patch.object(recovery.auth,'get_user_by_email') as lookup:
            reply=self.request()
            self.assertEqual(reply.status_code,200,reply.json)
            self.assertEqual(reply.json,{'status':'success','message':recovery.RESPONSE})
            self.assertEqual(self.request().json,reply.json)
            self.assertEqual([job['email'] for job in self.db.data[recovery.QUEUE].values()], ['person@example.test'])
            lookup.assert_not_called()
            self.assertNotIn('person@example.test',repr(self.db.data.get('password_recovery_limits')))

    def test_bad_input_and_injected_fields_do_not_enqueue(self):
        with patch.object(recovery,'reserve_delivery') as enqueue:
            for email in ('bad','x@example.test\nBcc:other@example.test','a'*255,None):
                self.assertEqual(self.request(email).status_code,400)
            self.assertEqual(self.request(link='https://attacker.example.test').status_code,400)
            enqueue.assert_not_called()

    def test_three_per_email_hour_and_cross_address_cooldown(self):
        self.assertTrue(recovery.reserve_delivery(self.db,'person@example.test','one'))
        self.assertFalse(recovery.reserve_delivery(self.db,'person@example.test','two'))
        for _ in range(2):
            for row in self.db.data['password_recovery_limits'].values(): row['lastAt']-=timedelta(minutes=2)
            self.assertTrue(recovery.reserve_delivery(self.db,'person@example.test','two'))
        for row in self.db.data['password_recovery_limits'].values(): row['lastAt']-=timedelta(minutes=2)
        self.assertFalse(recovery.reserve_delivery(self.db,'person@example.test','three'))

    def test_address_budget_applies_across_different_recipients(self):
        for number in range(15): self.assertTrue(recovery.reserve_delivery(self.db,f'person{number}@example.test','one'))
        self.assertFalse(recovery.reserve_delivery(self.db,'next@example.test','one'))

    def test_email_contains_branded_button_and_only_firebase_generated_reset_link(self):
        link='https://synthetic.example.test/action?oobCode=synthetic-only&mode=resetPassword'
        with patch.object(recovery.auth,'get_user_by_email',return_value=SimpleNamespace(disabled=False)),patch.object(recovery.auth,'generate_password_reset_link',return_value=link) as generate,patch.object(recovery.invitation_mail,'deliver_message') as smtp:
            recovery.deliver('person@example.test',self.config)
            generate.assert_called_once_with('person@example.test')
            message=smtp.call_args.args[0]
            self.assertEqual(message['To'],'person@example.test')
            self.assertEqual(message['From'],'EHR Nexus <sender@example.test>')
            html=message.get_body(preferencelist=('html',)).get_content()
            self.assertIn('Reset my password',html);self.assertIn('oobCode=synthetic-only&amp;mode=resetPassword',html)
            self.assertNotIn('%LINK%',html);self.assertNotIn('%EMAIL%',html)
            self.assertIn(link,message.get_body(preferencelist=('plain',)).get_content())

    def test_unknown_disabled_and_delivery_failure_never_send_again_or_leak(self):
        with patch.object(recovery.invitation_mail,'deliver_message') as smtp,patch.object(recovery.auth,'get_user_by_email',side_effect=recovery.auth.UserNotFoundError('private')):
            recovery.deliver('unknown@example.test',self.config);smtp.assert_not_called()
        with patch.object(recovery.invitation_mail,'deliver_message') as smtp,patch.object(recovery.auth,'get_user_by_email',return_value=SimpleNamespace(disabled=True)):
            recovery.deliver('disabled@example.test',self.config);smtp.assert_not_called()
        with patch.object(recovery.auth,'get_user_by_email',return_value=SimpleNamespace(disabled=False)),patch.object(recovery.auth,'generate_password_reset_link',return_value='https://synthetic.test'),patch.object(recovery.invitation_mail,'deliver_message',side_effect=RuntimeError('private')) as smtp:
            recovery.deliver('person@example.test',self.config);smtp.assert_called_once()

    def test_worker_leases_durable_jobs_and_removes_recipient_after_delivery(self):
        self.assertEqual(self.request().status_code, 200)
        original = self.db.collection
        def collection(name):
            query = original(name)
            if name == recovery.QUEUE:
                query.where = lambda **filters: query
            return query
        with patch.object(self.db, 'collection', side_effect=collection), patch.object(recovery, 'deliver') as delivery:
            recovery.process_pending_delivery(self.db)
            recovery.process_pending_delivery(self.db)
        delivery.assert_called_once_with('person@example.test', self.config)
        self.assertFalse(self.db.data[recovery.QUEUE])

    def test_missing_configuration_has_same_safe_error_for_all_addresses(self):
        with patch.object(recovery.invitation_mail,'configuration',side_effect=RuntimeError('private credential')):
            first=self.request('known@example.test');second=self.request('unknown@example.test')
            self.assertEqual(first.status_code,503);self.assertEqual(second.status_code,503)
            self.assertEqual(first.json['message'],second.json['message'])
            self.assertNotIn('private',repr(first.json))


if __name__=='__main__':unittest.main()

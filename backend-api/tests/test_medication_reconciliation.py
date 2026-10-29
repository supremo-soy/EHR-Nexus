import copy
import unittest
import test_phase1_access as fixture


class MedicationReconciliationTests(unittest.TestCase):
    setUp = fixture.Phase1AccessTests.setUp
    call = fixture.Phase1AccessTests.call

    def seed(self):
        self.db.data['medications']={'legacy':{'patientId':'record-a','name':'Synthetic','status':'Active'}}

    def test_missing_or_stale_revision_cannot_replace_a_newer_clinical_decision(self):
        self.seed()
        row=self.call('doctor-a','get','/medications/record-a').json[0]
        self.assertEqual(row['revision'],0)
        body={'status':'Discontinued','reason':'Synthetic reviewed discontinuation','expectedRevision':0}
        response=self.call('doctor-a','put','/medications/legacy',json=body)
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(response.json['medication']['revision'],1)
        saved=copy.deepcopy(self.db.data['medications']['legacy'])
        lock=copy.deepcopy(self.db.data['medication_revisions'])
        audits=copy.deepcopy(self.db.data['auditLogs'])
        stale=self.call('doctor-b','put','/medications/legacy',json={**body,'status':'Completed','reason':'Older decision'})
        self.assertEqual(stale.status_code,409,stale.json)
        self.assertEqual(self.db.data['medications']['legacy'],saved)
        self.assertEqual(self.db.data['medication_revisions'],lock)
        self.assertEqual(self.db.data['auditLogs'],audits)

    def test_explicit_fresh_correction_remains_possible_and_versions_keep_advancing(self):
        self.seed()
        body={'status':'Completed','reason':'Synthetic review','expectedRevision':0}
        self.assertEqual(self.call('doctor-a','put','/medications/legacy',json=body).status_code,200)
        response=self.call('doctor-b','put','/medications/legacy',json={**body,'expectedRevision':1,'status':'Discontinued'})
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(response.json['medication']['revision'],2)
        self.assertEqual(self.db.data['medication_revisions']['record-a']['revision'],2)

    def test_bad_versions_do_not_mutate_the_record(self):
        self.seed(); before=copy.deepcopy(self.db.data['medications'])
        body={'status':'Completed','reason':'Synthetic review'}
        for extra in ({},{'expectedRevision':True},{'expectedRevision':-1},{'expectedRevision':'0'}):
            self.assertEqual(self.call('doctor-a','put','/medications/legacy',json={**body,**extra}).status_code,400)
        self.assertEqual(before,self.db.data['medications'])

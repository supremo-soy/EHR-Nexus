"""Synthetic dashboard coverage for original-first doctor document review."""
import copy
import unittest
from datetime import datetime, timezone
from services.dashboard_metrics import metrics


class DoctorDocumentWorkflowTests(unittest.TestCase):
    def report(self, rows, doctor=True):
        return metrics(
            [{'id':'sample-patient', 'name':'Synthetic Patient', 'status':'active'},
             {'id':'unrelated-patient', 'name':'Unrelated Patient', 'status':'active'}],
            [], [{'id':'visit', 'patientId':'sample-patient', 'doctorId':'sample-doctor', 'status':'draft'}],
            rows, [], {'uid':'sample-doctor', 'role':'Doctor' if doctor else 'Administrator'},
            now=datetime(2026,10,15,tzinfo=timezone.utc))

    def test_document_review_clears_dashboard_without_promoting_observations(self):
        base={'patientId':'sample-patient','state':'extracted','filename':'synthetic.pdf',
              'fileUrl':'/synthetic.pdf','biomarkers':[{'name':'Synthetic observation','value':1}],
              'observationVerificationState':'unverified'}
        rows=[dict(base,id='awaiting'),dict(base,id='reviewed',documentReviewState='reviewed'),
              dict(base,id='replacement',documentReviewState='replacement-requested'),
              dict(base,id='replaced',replacedBy='awaiting'),dict(base,id='verified',state='verified')]
        original=copy.deepcopy(rows)
        result=self.report(rows)
        self.assertEqual(result['stats']['labResults']['value'],'1')
        self.assertEqual([row['id'] for row in result['alerts']],['lab-awaiting'])
        self.assertEqual(result['alerts'][0]['title'],'Document awaiting review')
        self.assertEqual(rows,original)
        self.assertEqual(rows[1]['observationVerificationState'],'unverified')

    def test_processing_and_intake_do_not_hide_originals_and_doctor_scope_is_retained(self):
        rows=[{'id':'reading','patientId':'sample-patient','state':'submitted','filename':'sample.pdf',
               'processingState':'reading','intakeState':'pending'},
              {'id':'imaging','patientId':'sample-patient','filename':'image.pdf','documentCategory':'imaging'},
              {'id':'other','patientId':'sample-patient','filename':'document.pdf','documentCategory':'other'},
              {'id':'legacy','patientId':'sample-patient','status':'ready'},
              {'id':'unrelated','patientId':'unrelated-patient','filename':'unrelated.pdf'}]
        result=self.report(rows)
        self.assertEqual(result['stats']['labResults']['value'],'4')
        self.assertEqual({row['message'] for row in result['alerts']},{'Laboratory report','Imaging report','Medical document'})
        self.assertNotIn('lab-unrelated',[row['id'] for row in result['alerts']])
        self.assertEqual(self.report(rows,doctor=False)['stats']['labResults']['value'],'5')

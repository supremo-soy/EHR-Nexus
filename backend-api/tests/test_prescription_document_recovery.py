import copy
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from services.upload_clearance import require_clean as real_require_clean
import test_phase2_workflows as workflows


class PrescriptionDocumentRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.fixture=workflows.Phase2WorkflowTests(); self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.db=self.fixture.db
        result=self.fixture.call('doctor-a','post','/consultations/complete',json=self.fixture.command)
        self.assertEqual(result.status_code,200,result.json)
        self.order_id=next(iter(self.db.data['document_jobs']))
        self.endpoint=f'/orders/{self.order_id}/document'
        gate=patch('services.upload_clearance.require_clean',side_effect=real_require_clean)
        gate.start();self.addCleanup(gate.stop)

    def render(self,*args,**kwargs):
        (Path(kwargs['upload_dir'])/kwargs['filename']).write_bytes(b'%PDF synthetic frozen prescription')

    def make_ready(self):
        with patch('routes.pdf_generator.generate_prescription_pdf',side_effect=self.render):
            response=self.fixture.call('doctor-a','post',self.endpoint)
        self.assertEqual(response.status_code,200,response.json)
        url=response.json['document']['url']
        return url,Path(self.fixture.directory.name)/url.rsplit('/',1)[-1]

    def test_missing_pdf_recovers_frozen_snapshot_and_retries_reuse_healthy_file(self):
        old_url,path=self.make_ready(); path.unlink()
        frozen=copy.deepcopy(self.db.data['document_jobs'][self.order_id])
        counts={name:len(self.db.data[name]) for name in ('consultations','orders','medications')}
        self.db.data['users']['doctor-a']['name']='Changed current profile'
        with patch('routes.pdf_generator.generate_prescription_pdf',side_effect=self.render) as renderer:
            response=self.fixture.call('doctor-a','post',self.endpoint)
            retry=self.fixture.call('doctor-a','post',self.endpoint)
        self.assertEqual(response.status_code,200,response.json)
        self.assertNotEqual(response.json['document']['url'],old_url)
        self.assertEqual(response.json,retry.json)
        self.assertEqual(renderer.call_count,1)
        self.assertEqual(renderer.call_args.args[0],frozen['prescription'])
        self.assertEqual(renderer.call_args.args[2],frozen['doctor'])
        self.assertEqual(renderer.call_args.args[3],{**frozen['patient'],'name':frozen['patient'].get('name') or 'Synthetic A'})
        self.assertEqual(counts,{name:len(self.db.data[name]) for name in counts})
        self.assertEqual(self.db.data['appointments']['a']['status'],'completed')

    def test_changed_bytes_or_missing_metadata_are_not_reused(self):
        old,path=self.make_ready();path.write_bytes(b'%PDF changed after clearance')
        with patch('routes.pdf_generator.generate_prescription_pdf',side_effect=self.render) as renderer:
            changed=self.fixture.call('doctor-a','post',self.endpoint)
        self.assertEqual(changed.status_code,200,changed.json)
        self.assertEqual(renderer.call_count,1)
        self.assertNotEqual(changed.json['document']['url'],old)
        url=changed.json['document']['url'];name=url.rsplit('/',1)[-1]
        del self.db.data['uploaded_files'][name]
        with patch('routes.pdf_generator.generate_prescription_pdf',side_effect=self.render):
            missing=self.fixture.call('doctor-a','post',self.endpoint)
        self.assertEqual(missing.status_code,200,missing.json)
        self.assertNotEqual(missing.json['document']['url'],url)

    def test_preview_uses_latest_signature_without_replacing_issued_pdf(self):
        import base64
        from io import BytesIO
        from PIL import Image, ImageDraw
        from routes.pdf_generator import generate_prescription_pdf

        _, path = self.make_ready()
        original_bytes = path.read_bytes()
        frozen = copy.deepcopy(self.db.data['document_jobs'][self.order_id])
        image = Image.new('RGBA', (320, 120))
        ImageDraw.Draw(image).line((140, 65, 220, 40), fill='black', width=3)
        encoded = BytesIO()
        image.save(encoded, 'PNG')
        signature = 'data:image/png;base64,' + base64.b64encode(encoded.getvalue()).decode()
        self.db.data['users']['doctor-a']['signatureUrl'] = signature
        endpoint = f'/orders/{self.order_id}/prescription-preview.pdf'
        with patch('routes.orders.generate_prescription_pdf', wraps=generate_prescription_pdf) as render:
            self.assertEqual(self.fixture.call('doctor-b', 'get', endpoint).status_code, 403)
            response = self.fixture.call('doctor-a', 'get', endpoint)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, 'application/pdf')
        self.assertTrue(response.data.startswith(b'%PDF'))
        self.assertEqual(render.call_count, 1)
        self.assertEqual(render.call_args.args[2]['signatureUrl'], signature)
        self.assertEqual(self.db.data['document_jobs'][self.order_id], frozen)
        self.assertEqual(path.read_bytes(), original_bytes)

    def test_other_doctor_and_active_render_lease_cannot_regenerate(self):
        _,path=self.make_ready();path.unlink()
        with patch('routes.pdf_generator.generate_prescription_pdf') as renderer:
            self.assertEqual(self.fixture.call('doctor-b','post',self.endpoint).status_code,403)
            self.db.data['document_jobs'][self.order_id]['leaseUntil']=datetime.now(timezone.utc)+timedelta(minutes=2)
            self.assertEqual(self.fixture.call('doctor-a','post',self.endpoint).status_code,409)
            renderer.assert_not_called()

    def test_failed_recovery_remains_explicit_and_retryable(self):
        _,path=self.make_ready();path.unlink()
        with patch('routes.pdf_generator.generate_prescription_pdf',side_effect=RuntimeError('Synthetic rendering failure')):
            failed=self.fixture.call('doctor-a','post',self.endpoint)
        self.assertEqual(failed.status_code,503,failed.json)
        self.assertEqual(self.db.data['document_jobs'][self.order_id]['status'],'failed')
        self.assertEqual(self.db.data['orders'][self.order_id]['documentStatus'],'failed')
        with patch('routes.pdf_generator.generate_prescription_pdf',side_effect=self.render):
            self.assertEqual(self.fixture.call('doctor-a','post',self.endpoint).status_code,200)

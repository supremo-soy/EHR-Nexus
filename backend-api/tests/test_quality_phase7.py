"""Local operational recovery/fault drills with synthetic data and isolated files."""
import copy,json,os,tempfile,unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from unittest.mock import patch,MagicMock
import test_phase1_access as fixtures
from services.operational_monitoring import publish,inbox,acknowledge,collect,policy
from services.recovery import encode,create_bundle,verify_bundle,verify_restored
from services.local_backups import verified_backup,retention_preview,apply_retention
from services.clinical_contract import ClinicalError

class LocalOperationsTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.Phase1AccessTests();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.db=self.fixture.db;self.db.project='demo-ehr-nexus';self.at=datetime.now(timezone.utc)
        self.good={'checkedAt':self.at.isoformat(),'readiness':{'database':True,'worker':True,'rateLimiter':True,'uploadStorage':True,'ai':True},
                   'queue':{'olderThan60Seconds':0,'expiredLeases':0,'failedLast15Minutes':0},'freePercent':80,'lastVerifiedBackupAt':self.at.isoformat()}

    def tick(self,sample,seconds):
        sample['checkedAt']=(self.at+timedelta(seconds=seconds)).isoformat();publish(self.db,sample)

    def test_worker_outage_is_durable_acknowledgement_does_not_resolve_and_recurrence_is_new(self):
        bad=copy.deepcopy(self.good);bad['readiness']['worker']=False;self.tick(bad,0)
        alert=inbox(self.db)['alerts'][0];self.assertEqual(alert['id'],'worker')
        acknowledge(self.db,{'role':'Administrator','uid':'admin'},'worker',{'expectedRevision':alert['revision']})
        self.assertTrue(inbox(self.db)['alerts'][0]['active']);self.assertTrue(inbox(self.db)['alerts'][0]['acknowledgedAt'])
        self.tick(bad,1);self.assertEqual(len(self.db.data['operational_events']),1)
        self.tick(copy.deepcopy(self.good),2);self.assertEqual(inbox(self.db)['alerts'],[])
        self.tick(bad,3);new=inbox(self.db)['alerts'][0];self.assertIsNone(new['acknowledgedAt']);self.assertEqual(new['incident'],2)
        with self.assertRaises(ClinicalError):acknowledge(self.db,{'role':'Administrator','uid':'admin'},'worker',{'expectedRevision':alert['revision']})

    def test_unknown_metrics_do_not_resolve_an_existing_disk_or_queue_incident(self):
        sample=copy.deepcopy(self.good);sample['freePercent']=1;sample['queue']['olderThan60Seconds']=2;self.tick(sample,0)
        sample['freePercent']=None;sample['queue']['olderThan60Seconds']=None;self.tick(sample,1)
        codes={a['id'] for a in inbox(self.db)['alerts']}
        self.assertTrue({'disk_low','queue_backlog','telemetry_unknown'}.issubset(codes))
        self.tick(copy.deepcopy(self.good),2);self.assertEqual(inbox(self.db)['alerts'],[])

    def test_old_collector_cannot_overwrite_newer_health_and_stale_samples_are_not_healthy(self):
        self.tick(copy.deepcopy(self.good),0)
        old=copy.deepcopy(self.good);old['checkedAt']=(self.at-timedelta(hours=1)).isoformat();old['readiness']['worker']=False;publish(self.db,old)
        self.assertEqual(inbox(self.db)['alerts'],[])
        self.db.data['operations']['local_monitor']['checkedAt']=(self.at-timedelta(hours=1)).isoformat()
        self.assertFalse(inbox(self.db)['monitorFresh'])

    def test_database_unavailable_spools_only_safe_local_failure_metadata(self):
        from operations_worker import cycle
        with tempfile.TemporaryDirectory(dir=self.fixture.directory.name) as folder:
            with patch('operations_worker.collect',side_effect=RuntimeError('PRIVATE token and patient body')),self.assertLogs(level='ERROR') as log:
                result=cycle(self.db,folder,folder)
            self.assertFalse(result['collectorAvailable']);self.assertNotIn('PRIVATE',str(log.output))
            text=Path(folder,'monitor.json').read_text();self.assertNotIn('PRIVATE',text);self.assertIn('false',text)

    def test_partial_telemetry_provider_and_backup_outages_remain_distinct(self):
        with patch('services.operational_monitoring.readiness',return_value=self.good['readiness']),\
             patch('services.operational_monitoring.queue_count',side_effect=[0,RuntimeError('private'),0]),\
             patch('services.operational_monitoring.shutil.disk_usage',side_effect=OSError('private')):
            sample=collect(self.db,'unused',lambda:False,at=self.at)
        self.assertIsNone(sample['queue']['expiredLeases']);self.assertFalse(sample['readiness']['ai'])
        self.assertFalse(sample['readiness']['uploadStorage']);publish(self.db,sample)
        codes={a['id'] for a in inbox(self.db)['alerts']};self.assertTrue({'ai','uploadStorage','backup_overdue','telemetry_unknown'}.issubset(codes))

    def test_alert_endpoints_are_admin_only_and_acknowledgement_requires_current_revision(self):
        self.good['readiness']['worker']=False;publish(self.db,self.good)
        with patch('routes.operations.firestore.client',return_value=self.db):
            for role in ('patient-a','secretary','doctor-a'):
                self.assertEqual(self.fixture.call(role,'get','/admin/operations/alerts').status_code,403)
            response=self.fixture.call('admin','get','/admin/operations/alerts');self.assertEqual(response.status_code,200)
            revision=response.json['data']['alerts'][0]['revision']
            url='/admin/operations/alerts/worker/acknowledge'
            self.assertEqual(self.fixture.call('admin','post',url,json={'expectedRevision':revision+1}).status_code,409)
            self.assertEqual(self.fixture.call('admin','post',url,json={'expectedRevision':revision}).status_code,200)

    def test_monitor_policy_rejects_non_numeric_or_unbounded_intervals(self):
        rules=policy();rules['checkIntervalSeconds']=True
        with patch('services.operational_monitoring.POLICY_PATH') as file:
            file.read_text.return_value=json.dumps(rules)
            with self.assertRaises(ValueError):policy()

    def test_ai_probe_rejects_an_html_fallback_or_wrong_engine_even_with_http_200(self):
        from operations_worker import probe_ai
        from clinical_core import ENGINE_VERSION,CONTRACT_VERSION
        response=MagicMock();response.__enter__.return_value=response;response.status=200
        with patch('operations_worker.build_opener') as opener,patch.dict(os.environ,{'AI_SERVICE_URL':'http://127.0.0.1:5599'}):
            opener.return_value.open.return_value=response
            for data in (b'<html>wrong service</html>',b'{"status":"healthy","engineVersion":"old"}',b'[]'):
                response.read.return_value=data;self.assertFalse(probe_ai())
            response.read.return_value=json.dumps({'status':'healthy','engineVersion':ENGINE_VERSION,'contractVersion':CONTRACT_VERSION}).encode()
            self.assertTrue(probe_ai())

    def test_worker_pipe_failure_is_safe_and_releases_the_owned_child(self):
        from worker import execute
        reader,writer,child=MagicMock(),MagicMock(),MagicMock()
        reader.poll.side_effect=OSError('PRIVATE invalid handle payload');child.is_alive.side_effect=[True,False]
        with patch('worker.mp.get_context') as context,self.assertLogs(level='WARNING') as log:
            context.return_value.Pipe.return_value=(reader,writer);context.return_value.Process.return_value=child
            self.assertEqual(execute({'kind':'suggest','args':[]}), (False,None))
        child.terminate.assert_called_once();child.close.assert_called_once();reader.close.assert_called_once()
        self.assertNotIn('PRIVATE',str(log.output))

class LocalBackupTests(unittest.TestCase):
    def setUp(self):
        self.temporary=tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[2]/'.cache');self.addCleanup(self.temporary.cleanup)
        self.root=Path(self.temporary.name);self.uploads=self.root/'uploads';self.uploads.mkdir();(self.uploads/'report.pdf').write_bytes(b'synthetic attachment')
        self.key=self.root/'separate.key';self.key.write_bytes(b'k'*32);self.destination=self.root/'backups'
        self.records={'patients/p':encode({'uid':'account','name':'Synthetic private name'}),'users/account':encode({'role':'Patient'}),
                      'consultations/signed':encode({'patientId':'p','status':'Finalized','soap':{'subjective':'Synthetic signed text'}}),
                      'consultations/signed/addenda/a':encode({'text':'Synthetic retained addendum'}),
                      'uploaded_files/report.pdf':encode({'state':'linked','patientId':'p'})}

    def test_verified_job_keeps_key_separate_and_creates_a_readback_receipt(self):
        receipt=verified_backup(self.records,self.uploads,'demo-source',self.key,self.destination)
        self.assertTrue(receipt['verified']);self.assertEqual(receipt['attachments'],1)
        self.assertNotIn('Synthetic',json.dumps(receipt));self.assertNotIn(b'Synthetic',Path(self.destination,receipt['bundle']).read_bytes())
        with self.assertRaises(ValueError):verified_backup(self.records,self.uploads,'demo-source',self.key,self.root)
        with self.assertRaises(ValueError):verified_backup(self.records,self.uploads,'demo-source',self.key,self.uploads/'backups')

    def test_storage_full_write_failure_preserves_the_last_verified_backup_and_receipt(self):
        receipt=verified_backup(self.records,self.uploads,'demo-source',self.key,self.destination)
        latest=(self.destination/'latest.json').read_bytes()
        with patch('services.local_backups.os.replace',side_effect=OSError('Synthetic storage full')):
            with self.assertRaises(OSError):verified_backup(self.records,self.uploads,'demo-source',self.key,self.destination)
        self.assertEqual((self.destination/'latest.json').read_bytes(),latest)
        self.assertTrue((self.destination/receipt['bundle']).exists());self.assertFalse(list(self.destination.glob('*.part')))

    def test_retention_preview_keeps_two_and_refuses_changed_candidates(self):
        at=datetime.now(timezone.utc)
        for days in (50,40,1):verified_backup(self.records,self.uploads,'demo-source',self.key,self.destination,at=at-timedelta(days=days))
        plan=retention_preview(self.destination,days=30,at=at);self.assertEqual(len(plan),1)
        candidate=self.destination/plan[0]['bundle'];candidate.write_bytes(b'corrupted')
        with self.assertRaises(ValueError):apply_retention(self.destination,plan)
        self.assertTrue(candidate.exists());self.assertEqual(len(list(self.destination.glob('*.enc'))),3)

    def test_reviewed_retention_removes_only_expired_owned_backups_and_keeps_two(self):
        at=datetime.now(timezone.utc)
        for days in (50,40,1):verified_backup(self.records,self.uploads,'demo-source',self.key,self.destination,at=at-timedelta(days=days))
        (self.destination/'unrelated.enc').write_bytes(b'not owned by this tool')
        plan=retention_preview(self.destination,days=30,at=at)
        self.assertEqual(apply_retention(self.destination,plan),1)
        self.assertTrue((self.destination/'unrelated.enc').exists())
        self.assertEqual(len(list(self.destination.glob('ehr-backup-*.enc'))),2)

    def test_scheduled_backup_window_is_expiring_project_bound_and_one_use(self):
        import sys
        from importlib.util import spec_from_file_location,module_from_spec
        spec=spec_from_file_location('local_backup_job_test',Path(__file__).resolve().parents[1]/'scripts/local_backup_job.py');module=module_from_spec(spec);spec.loader.exec_module(module)
        at=datetime.now(timezone.utc);ticket=self.root/'window.json'
        row={'project':'demo-source','issuedAt':at.isoformat(),'expiresAt':(at+timedelta(minutes=10)).isoformat(),'allWritersStopped':True,'apiMaintenanceConfirmed':True}
        ticket.write_text(json.dumps(row));module.consume_window(ticket,'demo-source',at)
        self.assertFalse(ticket.exists());self.assertTrue(ticket.with_name(ticket.name+'.consumed').exists())
        ticket.write_text(json.dumps(row))
        with self.assertRaises(ValueError):module.consume_window(ticket,'demo-source',at)
        ticket.with_name(ticket.name+'.consumed').unlink()
        with self.assertRaises(ValueError):module.consume_window(ticket,'wrong-project',at)
        with self.assertRaises(ValueError):module.consume_window(ticket,'demo-source',at+timedelta(hours=1))

    def test_windows_schedule_plan_is_disabled_and_uses_direct_quoted_arguments(self):
        from importlib.util import spec_from_file_location,module_from_spec
        from xml.etree import ElementTree as ET
        spec=spec_from_file_location('backup_schedule_test',Path(__file__).resolve().parents[1]/'scripts/plan_local_backup_schedule.py');module=module_from_spec(spec);spec.loader.exec_module(module)
        config={'project':'demo-ehr-nexus','keyFile':str(self.key),'uploads':str(self.uploads),'destination':str(self.destination),'envFile':str(self.root/'private environment.env'),'maintenanceTicket':str(self.root/'window.json')}
        tree=ET.fromstring(module.task_plan(config,'2026-10-17T23:00:00'))
        ns={'t':'http://schemas.microsoft.com/windows/2004/02/mit/task'}
        self.assertEqual(tree.find('t:Settings/t:Enabled',ns).text,'false')
        self.assertIn('--maintenance-ticket',tree.find('t:Actions/t:Exec/t:Arguments',ns).text)
        self.assertNotIn('password',ET.tostring(tree).decode().lower())

    def test_restore_readback_detects_signed_history_attachment_and_identity_corruption(self):
        from services.local_backups import configuration_fingerprints
        hashes=configuration_fingerprints(Path(__file__).resolve().parents[2])
        bundle=create_bundle(self.records,self.uploads,'demo-source',b'k'*32,{'configurationFingerprints':hashes})
        with patch('services.recovery.snapshot',return_value=self.records):
            result=verify_restored(object(),bundle,b'k'*32,self.uploads,{'account'},hashes)
            self.assertTrue(result['localChecksComplete'])
            self.assertFalse(verify_restored(object(),bundle,b'k'*32,self.uploads,set(),hashes)['localChecksComplete'])
            (self.uploads/'report.pdf').write_bytes(b'wrong file')
            self.assertFalse(verify_restored(object(),bundle,b'k'*32,self.uploads,{'account'},hashes)['attachmentsMatch'])
        changed=copy.deepcopy(self.records);changed['consultations/signed/addenda/a']=encode({'text':'changed'})
        with patch('services.recovery.snapshot',return_value=changed):self.assertFalse(verify_restored(object(),bundle,b'k'*32,self.uploads)['documentsMatch'])

    def test_expansion_and_unlisted_entries_are_refused_before_restore(self):
        import io,zipfile
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        archive=io.BytesIO()
        with zipfile.ZipFile(archive,'w') as target:
            target.writestr('manifest.json',json.dumps({'version':5,'quiesced':True,'records':{},'files':{}}));target.writestr('unexpected','private')
        nonce=b'n'*12;bundle=b'ENX5'+nonce+AESGCM(b'k'*32).encrypt(nonce,archive.getvalue(),b'ENX5')
        with self.assertRaises(ValueError):verify_bundle(bundle,b'k'*32)
        with patch('services.recovery.MAX_LOCAL_BYTES',32):
            with self.assertRaises(ValueError):create_bundle(self.records,self.uploads,'demo',b'k'*32)

    def test_local_preflight_reports_flags_without_exposing_secrets(self):
        from services.local_preflight import inspect_configuration
        root=Path(__file__).resolve().parents[2]
        env={'FIRESTORE_EMULATOR_HOST':'127.0.0.1:48089','GCLOUD_PROJECT':'demo-ehr-nexus','UPLOAD_FOLDER':str(self.uploads),'INTERNAL_AI_SECRET':'synthetic-secret-value-which-is-private'}
        result=inspect_configuration(env,root);self.assertTrue(result['passed'],result)
        self.assertNotIn('synthetic-secret-value',json.dumps(result));self.assertFalse(result['hostingIncluded'])
        env['GCLOUD_PROJECT']='real-project';env['DASHBOARD_MATERIALIZED']='maybe'
        self.assertFalse(inspect_configuration(env,root)['passed'])

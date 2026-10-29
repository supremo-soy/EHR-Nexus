"""Synthetic request provenance, retained attachment gaps and backup/restore contracts."""
import copy
import json
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch
import test_request_approvals as approvals
import test_request_extras as extras
from services.recovery import encode, create_bundle, verify_bundle, restore_empty, verify_restored
from services.local_backups import verified_backup, retention_preview
from services.operational_monitoring import collect


class RestoreStore:
    project='demo-isolated-target'
    def __init__(self): self.records={}
    def collections(self): return []
    def document(self,path): return path
    def batch(self):
        store=self
        class Batch:
            def __init__(self): self.rows=[]
            def create(self,path,row): self.rows.append((path,row))
            def commit(self): store.records.update(self.rows)
        return Batch()


class DocumentBackupBoundaries(unittest.TestCase):
    def setUp(self):
        self.flow=approvals.RequestApprovalTests();self.flow.setUp();self.addCleanup(self.flow.doCleanups)
        self.db=self.flow.db;self.db.project='demo-synthetic'
        self.storage=tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[2]/'.cache');self.addCleanup(self.storage.cleanup)
        self.root=Path(self.storage.name);self.key=self.root/'separate.key';self.key.write_bytes(b'k'*32)
        self.uploads=Path(self.flow.directory.name)
    def records(self):
        return {collection+'/'+key:encode(row) for collection,rows in self.db.data.items() for key,row in rows.items()}
    def approved(self):
        self.flow.awaiting()
        signed=self.flow.document('signed.pdf','doctor-a')
        response=self.flow.action('approve','doctor-a',fileUrl=signed,signedAcknowledged=True)
        self.assertEqual(response.status_code,200,response.json)
    def replace(self,changed=False):
        self.approved()
        if changed:(self.uploads/'signed.pdf').write_bytes(b'%PDF-changed original')
        else:(self.uploads/'signed.pdf').unlink()
        response=self.flow.action('recover',reason='Original signed attachment is unavailable')
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(self.flow.action('prepare',fileUrl=self.flow.document('new-draft.pdf'),doctorId='doctor-a').status_code,200)
        self.assertEqual(self.flow.action('approve','doctor-a',fileUrl=self.flow.document('new-final.pdf','doctor-a'),signedAcknowledged=True).status_code,200)
        self.assertEqual(self.flow.action('release').status_code,200)
    def test_missing_original_backup_is_created_verified_and_explicitly_incomplete(self):
        self.approved()
        healthy=create_bundle(self.records(),self.uploads,'demo-synthetic',b'k'*32)
        self.assertTrue(verify_bundle(healthy,b'k'*32)[0]['attachmentIntegrity']['complete'])
        (self.uploads/'signed.pdf').unlink()
        self.assertEqual(self.flow.action('recover',reason='Signed original is missing').status_code,200)
        self.assertEqual(self.flow.action('prepare',fileUrl=self.flow.document('new-draft.pdf'),doctorId='doctor-a').status_code,200)
        self.assertEqual(self.flow.action('approve','doctor-a',fileUrl=self.flow.document('new-final.pdf','doctor-a'),signedAcknowledged=True).status_code,200)
        self.assertEqual(self.flow.action('release').status_code,200)
        bundle=create_bundle(self.records(),self.uploads,'demo-synthetic',b'k'*32,{'configurationFingerprints':{'synthetic':'hash'}})
        manifest,files=verify_bundle(bundle,b'k'*32)
        self.assertFalse(manifest['attachmentIntegrity']['complete'])
        self.assertEqual(manifest['attachmentIntegrity']['exceptions'][0]['state'],'missing')
        self.assertEqual(self.db.data['uploaded_files']['signed.pdf']['state'],'linked')
        target=RestoreStore();restored=self.root/'restored'
        outcome=restore_empty(target,bundle,b'k'*32,restored)
        self.assertFalse(outcome['attachmentsComplete'])
        self.assertNotIn('signed.pdf',files)
        self.assertEqual(target.records['requests/'+self.flow.key]['status'],'Released')
        with patch('services.recovery.snapshot',return_value=manifest['records']):
            result=verify_restored(target,bundle,b'k'*32,restored,set(self.db.data['users']),{'synthetic':'hash'})
        self.assertTrue(result['bundleIntegrityPassed']);self.assertTrue(result['attachmentsMatch'])
        self.assertFalse(result['integrityPassed']);self.assertFalse(result['localChecksComplete'])
        self.assertEqual(result['declaredAttachmentExceptions'],1)
    def test_unexplained_missing_original_and_forged_markers_remain_blocked(self):
        self.replace()
        original=copy.deepcopy(self.db.data)
        marker=self.db.data['uploaded_files']['signed.pdf']['historicalIntegrity']
        self.assertEqual(marker['state'],'missing')
        for change in ('remove-audit','wrong-request','active-reference','wrong-hash'):
            with self.subTest(change=change):
                self.db.data=copy.deepcopy(original)
                item=self.db.data['uploaded_files']['signed.pdf']['historicalIntegrity']
                if change=='remove-audit': self.db.data['requests/'+self.flow.key+'/document_recoveries']={}
                if change=='wrong-request': item['requestId']='other-request'
                if change=='active-reference': self.db.data['requests'][self.flow.key]['fileUrl']='/api/v1/upload/signed.pdf'
                if change=='wrong-hash': item['expectedSha256']='a'*64
                with self.assertRaises(ValueError):create_bundle(self.records(),self.uploads,'demo-synthetic',b'k'*32)
        self.db.data=copy.deepcopy(original)
        self.db.data['uploaded_files']['signed.pdf'].pop('historicalIntegrity')
        with self.assertRaises(ValueError):create_bundle(self.records(),self.uploads,'demo-synthetic',b'k'*32)
    def test_changed_original_bytes_are_retained_but_not_reported_as_complete(self):
        self.replace(changed=True)
        bundle=create_bundle(self.records(),self.uploads,'demo-synthetic',b'k'*32)
        manifest,files=verify_bundle(bundle,b'k'*32)
        self.assertEqual(files['signed.pdf'],b'%PDF-changed original')
        self.assertEqual(manifest['attachmentIntegrity']['exceptions'][0]['state'],'changed')
        self.assertFalse(manifest['attachmentIntegrity']['complete'])
    def test_incomplete_receipt_cannot_displace_complete_backups_or_clear_backup_health(self):
        self.approved();at=datetime.now(timezone.utc)
        destination=self.root/'backups'
        for days in (50,40):verified_backup(self.records(),self.uploads,'demo-synthetic',self.key,destination,at=at-timedelta(days=days))
        (self.uploads/'signed.pdf').unlink()
        self.assertEqual(self.flow.action('recover',reason='Historical signed bytes missing').status_code,200)
        receipt=verified_backup(self.records(),self.uploads,'demo-synthetic',self.key,destination,at=at)
        self.assertTrue(receipt['verified']);self.assertFalse(receipt['attachmentsComplete'])
        self.assertEqual(receipt['declaredAttachmentExceptions'],1)
        self.assertNotIn('signed.pdf',json.dumps(receipt))
        self.assertEqual(retention_preview(destination,at=at),[])
        sample=collect(self.db,self.uploads,lambda:True,receipt,at=at)
        self.assertIsNone(sample['lastVerifiedBackupAt'])
    def test_restoring_exact_original_bytes_removes_the_actual_completeness_gap(self):
        self.replace()
        (self.uploads/'signed.pdf').write_bytes(b'%PDF-synthetic signed content')
        manifest,_=verify_bundle(create_bundle(self.records(),self.uploads,'demo-synthetic',b'k'*32),b'k'*32)
        self.assertTrue(manifest['attachmentIntegrity']['complete'])


class ManualReplacementProvenance(unittest.TestCase):
    def setUp(self):
        self.flow=extras.RequestExtrasTests();self.flow.setUp();self.addCleanup(self.flow.doCleanups)
        self.db=self.flow.db
    def document(self,name,owner):
        (Path(self.flow.directory.name)/name).write_bytes(b'%PDF-synthetic manually reviewed document')
        self.db.data.setdefault('uploaded_files',{})[name]={'state':'unattached','ownerId':owner,'originalFilename':name}
        return '/api/v1/upload/'+name
    def test_manual_replacement_clears_obsolete_source_and_requires_fresh_approval(self):
        old=self.flow.draft();source=copy.deepcopy(old['draftSource'])
        self.assertEqual(self.flow.action('return','doctor-a',reason='Prepare a manual replacement').status_code,200)
        self.db.data.setdefault('consultations/signed/addenda',{})['amendment']={'text':'Synthetic reviewed addendum','created_at':datetime.now(timezone.utc)}
        response=self.flow.action('prepare',fileUrl=self.document('manual.pdf','secretary'),doctorId='doctor-a')
        self.assertEqual(response.status_code,200,response.json)
        self.assertIsNone(self.db.data['requests'][self.flow.key]['draftSource'])
        audits=list(self.db.data['requests/'+self.flow.key+'/document_recoveries'].values())
        self.assertEqual(audits[0]['draftSource'],source)
        self.assertEqual(audits[0]['kind'],'document-replacement')
        self.assertEqual(self.flow.action('release').status_code,409)
        response=self.flow.action('approve','doctor-a',fileUrl=self.document('manual-signed.pdf','doctor-a'),signedAcknowledged=True)
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(self.flow.action('release').status_code,200)
        patient=self.flow.call('patient-a','get','/requests/').json[0]
        self.assertNotIn('draftSource',patient);self.assertNotIn('document_recoveries',patient)
    def test_generated_replacement_keeps_fingerprint_protection(self):
        self.flow.draft()
        self.assertEqual(self.flow.action('return','doctor-a',reason='Regenerate from updated records').status_code,200)
        revision=self.db.data['requests'][self.flow.key]['revision']
        result=self.flow.call('secretary','post',self.flow.path+'/draft',json={'expectedRevision':revision,'sourceType':'consultation','sourceId':'signed','doctorId':'doctor-a'})
        self.assertEqual(result.status_code,200,result.json)
        self.assertTrue(self.db.data['requests'][self.flow.key]['draftSource'])
        self.db.data.setdefault('consultations/signed/addenda',{})['later']={'text':'Later synthetic addendum','created_at':datetime.now(timezone.utc)}
        self.assertEqual(self.flow.action('approve','doctor-a',fileUrl=self.document('stale-final.pdf','doctor-a'),signedAcknowledged=True).status_code,409)

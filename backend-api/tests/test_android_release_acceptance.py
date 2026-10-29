"""Release-gate failures use synthetic ZIPs/tool replies; never build or sign an APK."""
import copy
from datetime import datetime,timezone
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from scripts import android_release_acceptance as gate


class AndroidReleaseAcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.firebase=self.root/'android-app/app/google-services.json';self.firebase.parent.mkdir(parents=True);self.firebase.write_text('{"synthetic":true}')
        self.config={'apiOrigin':'https://api.example.test/api/v1/','webOrigin':'https://portal.example.test','versionCode':7,'versionName':'1.2.3',
                     'firebaseProjectId':'demo-clinic','certificateSha256':'a'*64,'deviceMatrix':['clinic-primary','clinic-secondary']}
        self.inputs={key:self.config[key] for key in ('apiOrigin','webOrigin','versionCode','versionName','firebaseProjectId')}
        self.inputs.update(sourceDigest='b'*64,firebaseConfigSha256=gate.sha(self.firebase))
        self.apk=self.root/'synthetic.apk'
        self.tools=[SimpleNamespace(returncode=0,stdout='Signer #1 certificate SHA-256 digest: '+'a'*64),SimpleNamespace(returncode=0,stdout="package: name='com.example.ehrnexus' versionCode='7' versionName='1.2.3'\nsdkVersion:'26'")]

    def package(self,inputs=None):
        with zipfile.ZipFile(self.apk,'w') as package:package.writestr('assets/ehr-release-inputs.json',json.dumps(inputs if inputs is not None else self.inputs))

    def inspect(self):return gate.verify_apk(self.apk,'synthetic-apksigner','synthetic-aapt',self.config,'b'*64,self.root)

    def test_feature_matrix_covers_all_audited_rows_and_existing_sources(self):
        policy=json.loads(gate.POLICY.read_text(encoding='utf-8'));self.assertEqual(len(policy['features']),31);self.assertEqual(gate.validate_policy(policy),[])
        self.assertTrue(all(row['status']!='accepted' for row in policy['features']))
        policy['features'].pop();self.assertTrue(gate.validate_policy(policy))

    def test_unconfigured_release_and_unsafe_origins_never_pass(self):
        self.assertTrue(gate.release_config_errors({}));self.assertTrue(gate.release_config_errors([]))
        for value in ('http://api.example.test/api/v1/','https://user:password@api.example.test/api/v1/','https://api.example.test/api/v1/?key=x','https://api.example.test/','https://api.example.test\\evil/api/v1/'):
            self.assertFalse(gate.https_origin(value,True),value)
        self.assertEqual(gate.release_config_errors(self.config),[])

    def test_missing_receipt_does_not_run_sdk_or_claim_signed_acceptance(self):
        with zipfile.ZipFile(self.apk,'w') as package:package.writestr('unrelated','synthetic')
        with patch.object(gate.subprocess,'run') as sdk:self.assertFalse(self.inspect()['passed']);sdk.assert_not_called()

    def test_changed_source_origin_or_firebase_config_invalidates_signed_receipt(self):
        for changed in ({'sourceDigest':'c'*64},{'apiOrigin':'https://other.example.test/api/v1/'},{'firebaseConfigSha256':'0'*64}):
            self.package({**self.inputs,**changed})
            with patch.object(gate.subprocess,'run') as sdk:self.assertFalse(self.inspect()['passed']);sdk.assert_not_called()

    def test_exact_signature_receipt_and_manifest_pass_only_artifact_inspection(self):
        self.package()
        with patch.object(gate.subprocess,'run',side_effect=self.tools):
            result=self.inspect();self.assertTrue(result['passed']);self.assertEqual(result['apkSha256'],gate.sha(self.apk));self.assertEqual(result['certificateSha256'],'a'*64)
        self.assertNotIn('releaseReady',result) # Artifact inspection alone is not release acceptance.

    def test_wrong_certificate_or_debug_certificate_is_rejected(self):
        self.package()
        for text in ('Signer #1 certificate SHA-256 digest: '+'c'*64,'Signer #1 certificate DN: CN=Android Debug\nSigner #1 certificate SHA-256 digest: '+'a'*64):
            with patch.object(gate.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout=text)):
                self.assertFalse(self.inspect()['passed'])

    def test_wrong_package_version_or_debuggable_apk_is_rejected(self):
        self.package()
        for manifest in (self.tools[1].stdout.replace("'7'","'6'"),self.tools[1].stdout.replace('com.example.ehrnexus','another.package'),self.tools[1].stdout+'\napplication-debuggable'):
            with patch.object(gate.subprocess,'run',side_effect=[self.tools[0],SimpleNamespace(returncode=0,stdout=manifest)]):self.assertFalse(self.inspect()['passed'])

    def test_stale_human_evidence_or_missing_review_cannot_close_a_feature(self):
        policy={'features':[{'id':'D11'}],'humanChecks':['clinicianReview']};file=self.root/'synthetic-review.txt';file.write_text('Synthetic test fixture, not real clinical acceptance')
        row={'id':'D11','status':'passed','reviewer':'Synthetic fixture reviewer','reviewedAt':datetime.now(timezone.utc).isoformat(),
             'sourceDigest':'b'*64,'apkSha256':'d'*64,'evidence':file.name,'evidenceSha256':gate.sha(file)}
        data={'checks':[row,{**row,'id':'clinicianReview'}]}
        self.assertEqual(gate.validate_attestations(data,policy,'b'*64,'d'*64,self.root),[])
        changed=copy.deepcopy(data);changed['checks'][0]['sourceDigest']='0'*64
        self.assertTrue(gate.validate_attestations(changed,policy,'b'*64,'d'*64,self.root))
        self.assertTrue(gate.validate_attestations({'checks':[row]},policy,'b'*64,'d'*64,self.root))
        file.write_text('Changed evidence');self.assertTrue(gate.validate_attestations(data,policy,'b'*64,'d'*64,self.root))

    def test_build_configuration_changes_rebind_candidate_digest(self):
        build=self.root/'android-app/app/build.gradle.kts';build.write_text('synthetic first build inputs')
        before=gate.source_digest(gate.fingerprints(self.root));build.write_text('synthetic changed build inputs')
        self.assertNotEqual(before,gate.source_digest(gate.fingerprints(self.root)))

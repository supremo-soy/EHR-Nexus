"""Audit gates must reject unavailable or contradictory evidence, not fail open."""
import importlib.util
import hashlib
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('dependency_security', Path(__file__).resolve().parents[2] / 'security-tests/quality/dependency_security.py')
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


def npm(severity=None):
    counts = dict.fromkeys((*gate.SEVERITIES, 'total'), 0)
    rows = {}
    if severity:
        counts[severity] = counts['total'] = 1
        rows['synthetic-package'] = {'severity': severity, 'via': ['private scanner text']}
    return {'auditReportVersion': 2, 'vulnerabilities': rows, 'metadata': {'vulnerabilities': counts}}


class DependencySecurityTests(unittest.TestCase):
    def test_clean_and_high_build_graphs(self):
        self.assertTrue(gate.npm_summary(npm())['passed'])
        for severity in ('high', 'critical'):
            self.assertFalse(gate.npm_summary(npm(severity))['passed'])

    def test_moderate_is_visible_not_a_high_clearance_exception(self):
        result = gate.npm_summary(npm('moderate'))
        self.assertTrue(result['passed'])
        self.assertEqual(result['counts']['moderate'], 1)
        self.assertNotIn('private scanner text', str(result))

    def test_unavailable_and_contradictory_audits_are_rejected(self):
        contradictory = npm('high'); contradictory['metadata']['vulnerabilities']['high'] = 0
        unknown = npm('low'); unknown['vulnerabilities']['synthetic-package']['severity'] = 'unknown'
        for report in ({}, {'error': {'message': 'private text'}}, {'auditReportVersion':2,'metadata':[]}, contradictory, unknown):
            with self.assertRaises(ValueError): gate.npm_summary(report)

    def test_python_findings_and_skips_block_clearance(self):
        self.assertTrue(gate.python_summary({'dependencies': [{'name': 'synthetic', 'vulns': []}]})['passed'])
        self.assertFalse(gate.python_summary({'dependencies': [{'name': 'synthetic', 'vulns': [{'id': 'CVE-2026-0000', 'fix_versions': ['2.0']}]}]})['passed'])
        with self.assertRaises(ValueError): gate.python_summary({'dependencies': [{'skip_reason': 'unavailable'}]})
        with self.assertRaises(ValueError): gate.python_summary({'dependencies': []})

    def test_timeout_invalid_json_and_nonzero_empty_report_fail_closed(self):
        clean = b'{"auditReportVersion":2,"vulnerabilities":{},"metadata":{"vulnerabilities":{"info":0,"low":0,"moderate":0,"high":0,"critical":0,"total":0}}}'
        for result in (subprocess.CompletedProcess([], 1, clean), subprocess.CompletedProcess([], 0, b'private text'), subprocess.CompletedProcess([], 2, clean)):
            with patch.object(gate.subprocess, 'run', return_value=result):
                self.assertFalse(gate.run_audit(['synthetic'], Path.cwd(), gate.npm_summary)['passed'])
        with patch.object(gate.subprocess, 'run', side_effect=subprocess.TimeoutExpired('synthetic', 1)):
            self.assertFalse(gate.run_audit(['synthetic'], Path.cwd(), gate.npm_summary)['available'])

    def test_action_and_base_images_are_immutable(self):
        self.assertTrue(gate.supply_chain_policy()['passed'])

    def test_moderate_review_is_exact_bounded_and_cannot_waive_high_findings(self):
        audit=gate.npm_summary(npm('moderate'))
        policy={'owner':'Engineering maintainer','exposure':'Test CLI only','mitigation':'Isolated demo project',
                'expiresAt':'2026-10-31T00:00:00+00:00','packages':['synthetic-package'],
                'lockSha256':hashlib.sha256(b'synthetic lock').hexdigest()}
        now=datetime(2026,10,17,tzinfo=timezone.utc)
        self.assertTrue(gate.tooling_review(audit,policy,b'synthetic lock',now)['passed'])
        self.assertFalse(gate.tooling_review(audit,policy,b'changed lock',now)['passed'])
        self.assertFalse(gate.tooling_review(audit,policy,b'synthetic lock',datetime(2026,11,1,tzinfo=timezone.utc))['passed'])
        self.assertFalse(gate.tooling_review(gate.npm_summary(npm('high')),policy,b'synthetic lock',now)['passed'])

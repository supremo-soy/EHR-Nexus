"""Synthetic disclosure probes; no real providers or clinical data."""
import asyncio
import importlib.util
import json
import logging
import pathlib
import unittest
from unittest.mock import patch
import test_phase1_access as fixtures
from clinical_core.safe_access_logging import RedactRequestTarget
from services.clinical_contract import ClinicalError,object_payload
from services.public_errors import expected_error,normalize_error
from flask import g,jsonify

SENTINEL='PRIVATE_CLINICAL_SENTINEL sk_test_fixture_only C:\\private\\patient.txt'

class SecurityPhase5Tests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.Phase1AccessTests();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.app=fixtures.server.app

    def test_normalization_keeps_status_headers_and_safe_reference(self):
        for status in (400,401,403,404,409,422,428,429,500,503):
            with self.subTest(status=status),self.app.test_request_context('/'):
                g.request_id='a'*32
                response=jsonify(message=SENTINEL,details=SENTINEL);response.status_code=status
                response.headers['Access-Control-Allow-Origin']='http://localhost:5173'
                response.headers['Retry-After']='30'
                self.assertIs(normalize_error(response),response)
                self.assertEqual(response.status_code,status)
                self.assertEqual(response.headers['Retry-After'],'30')
                self.assertEqual(response.headers['Access-Control-Allow-Origin'],'http://localhost:5173')
                self.assertEqual(response.json['requestId'],'a'*32)
                self.assertNotIn('PRIVATE_CLINICAL_SENTINEL',response.get_data(as_text=True))

    def test_expected_validation_is_actionable_but_unknown_keys_are_not_echoed(self):
        with self.app.test_request_context('/'):
            g.request_id='a'*32
            response=normalize_error(expected_error(ClinicalError('Select a patient before continuing.',422)))
            self.assertEqual(response.json['message'],'Select a patient before continuing.')
            with self.assertRaises(ClinicalError) as error:object_payload({SENTINEL:True},allowed={'name'})
            self.assertNotIn('PRIVATE_CLINICAL_SENTINEL',str(error.exception))

    def test_http_error_headers_survive_without_untrusted_description(self):
        from werkzeug.exceptions import MethodNotAllowed,TooManyRequests
        with self.app.test_request_context('/'):
            g.request_id='a'*32
            for error,header,value in [(MethodNotAllowed(valid_methods=['GET'],description=SENTINEL),'Allow','GET'),
                (TooManyRequests(description=SENTINEL,retry_after=30),'Retry-After','30')]:
                response=normalize_error(fixtures.server.handle_exception(error))
                self.assertEqual(response.status_code,error.code)
                self.assertEqual(response.headers[header],value)
                self.assertNotIn('PRIVATE_CLINICAL_SENTINEL',response.get_data(as_text=True))

    def test_failed_historical_task_cannot_publish_stored_exceptions_or_partial_result(self):
        self.fixture.db.data.setdefault('tasks',{})['safe-task']={'ownerId':'doctor-a','status':'FAILED','error':SENTINEL,'result':SENTINEL}
        response=self.fixture.call('doctor-a','get','/tasks/safe-task')
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(response.json['status'],'FAILED');self.assertIsNone(response.json['result'])
        self.assertNotIn('PRIVATE_CLINICAL_SENTINEL',response.get_data(as_text=True))

    def test_route_dependency_failure_has_cors_id_and_no_disclosure(self):
        original=fixtures.server.db.collection
        def collection(name):
            if name=='tasks':raise RuntimeError(SENTINEL)
            return original(name)
        with patch.object(fixtures.server.db,'collection',side_effect=collection),self.assertLogs('operations',level='INFO') as captured:
            response=self.fixture.client.get('/api/v1/tasks/safe-task',headers={'Origin':'http://localhost:5173','Authorization':'Bearer doctor-a'})
        self.assertEqual(response.status_code,500)
        self.assertRegex(response.json['requestId'],'^[a-f0-9]{32}$')
        self.assertEqual(response.headers['X-Request-ID'],response.json['requestId'])
        self.assertEqual(response.headers['Access-Control-Allow-Origin'],'http://localhost:5173')
        self.assertNotIn('PRIVATE_CLINICAL_SENTINEL',response.get_data(as_text=True)+repr(captured.output))

    def test_access_redaction_retains_levels_and_status(self):
        for message,args in [('127.0.0.1 - "GET /?patient=PRIVATE_CLINICAL_SENTINEL HTTP/1.1" 500 -',()),
            ('%s - "%s %s HTTP/%s" %d',('127.0.0.1','POST','/PRIVATE_CLINICAL_SENTINEL','1.1',403)),
            ('Bad request syntax PRIVATE_CLINICAL_SENTINEL',())]:
            record=logging.LogRecord('werkzeug',logging.WARNING,'',1,message,args,None)
            self.assertTrue(RedactRequestTarget().filter(record))
            self.assertNotIn('PRIVATE_CLINICAL_SENTINEL',record.getMessage())
            self.assertEqual(record.levelno,logging.WARNING)
            self.assertRegex(record.getMessage(),'500|403|400')

    def test_gateway_failure_logs_only_class_and_keeps_failed_local_execution_failed(self):
        from services.ai import ai_client
        with patch.object(ai_client,'INTERNAL_SECRET','synthetic'),patch.object(ai_client.urllib.request,'urlopen',side_effect=RuntimeError(SENTINEL)),patch.object(ai_client,'local_correlate',side_effect=RuntimeError(SENTINEL)),self.assertLogs(ai_client.logger,level='WARNING') as captured:
            with self.assertRaises(RuntimeError):ai_client.correlate_diagnostics({},[],{})
        self.assertNotIn('PRIVATE_CLINICAL_SENTINEL',repr(captured.output))

    def test_support_submission_failure_does_not_echo_description_or_provider_error(self):
        with patch('routes.account.atomic',side_effect=RuntimeError(SENTINEL)),self.assertLogs('operations',level='INFO') as captured:
            response=self.fixture.call('doctor-a','post','/account/issues',json={'category':'Other','description':SENTINEL,'version':'synthetic'})
        self.assertEqual(response.status_code,503,response.json)
        self.assertNotIn('PRIVATE_CLINICAL_SENTINEL',response.get_data(as_text=True)+repr(captured.output))

    def test_ocr_worker_failure_cannot_transfer_exception_payload_or_log_it(self):
        import worker
        from unittest.mock import Mock
        connection=Mock()
        with patch('services.document_processing.read_saved_document',side_effect=RuntimeError(SENTINEL)),self.assertLogs(level='WARNING') as captured:
            worker.calculate(connection,'lab-read',['synthetic.pdf'])
        connection.send.assert_called_once_with((False,None));connection.close.assert_called_once()
        self.assertNotIn('PRIVATE_CLINICAL_SENTINEL',repr(captured.output))

class PrivateAiErrors(unittest.IsolatedAsyncioTestCase):
    async def test_real_asgi_validation_and_unexpected_failure_preserve_cors_without_inputs(self):
        from fastapi import FastAPI
        from pydantic import BaseModel
        from starlette.middleware.cors import CORSMiddleware
        import httpx
        source=pathlib.Path(__file__).resolve().parents[2]/'Ai-System'/'safe_errors.py'
        spec=importlib.util.spec_from_file_location('phase5_ai_errors',source);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        app=FastAPI();module.install(app)
        app.add_middleware(CORSMiddleware,allow_origins=['http://localhost:5173'])
        class Input(BaseModel):value:int
        @app.post('/validate')
        async def validate(body:Input):return {'value':body.value}
        @app.get('/fail')
        async def fail():raise RuntimeError(SENTINEL)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://synthetic.test') as client:
            with self.assertLogs('operations',level='INFO') as captured:
                for path,method,body,status in [('/validate','POST',{'value':SENTINEL},422),('/fail','GET',None,500)]:
                    response=await asyncio.wait_for(client.request(method,path,json=body,headers={'Origin':'http://localhost:5173','X-Request-ID':'b'*32}),5)
                    self.assertEqual(response.status_code,status,response.text)
                    self.assertEqual(response.headers['x-request-id'],'b'*32)
                    self.assertEqual(response.headers['access-control-allow-origin'],'http://localhost:5173')
                    self.assertNotIn('PRIVATE_CLINICAL_SENTINEL',response.text)
                self.assertNotIn('PRIVATE_CLINICAL_SENTINEL',repr(captured.output))

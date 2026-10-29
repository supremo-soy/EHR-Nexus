import copy
import os
import unittest
from unittest.mock import patch
import test_phase1_access as fixture
from services.order_assignments import normalize_missing_assignments


class OrderAssignmentQueryTests(unittest.TestCase):
    setUp = fixture.Phase1AccessTests.setUp
    call = fixture.Phase1AccessTests.call

    def test_other_doctor_history_cannot_exhaust_this_doctors_order_budget(self):
        self.db.data['orders']={f'foreign-{i}':{'doctorId':'doctor-b','patientId':'record-b'} for i in range(1001)}
        self.db.data['orders']['mine']={'doctorId':'doctor-a','patientId':'record-a'}
        for key,value in [('null',None),('empty',''),('unknown','unknown'),('legacy-none','None')]:
            self.db.data['orders'][key]={'doctorId':value,'patientId':'record-a'}
        from routes.orders import bounded_rows
        with patch.dict(os.environ,{'LEGACY_QUERY_LIMIT':'1000'}), patch('routes.orders.bounded_rows',wraps=bounded_rows) as queries:
            response=self.call('doctor-a','get','/orders')
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual({row['id'] for row in response.json},{'mine','null','empty','unknown','legacy-none'})
        self.assertTrue(all(call.args[0].filters for call in queries.call_args_list))

    def test_missing_assignment_normalization_is_dry_run_safe_and_idempotent(self):
        self.db.data['orders']={'missing':{'patientId':'record-a','details':'Synthetic retained content'},
                                'assigned':{'doctorId':'doctor-b','patientId':'record-a'}}
        before=copy.deepcopy(self.db.data['orders'])
        counts=normalize_missing_assignments(self.db)
        self.assertEqual(counts,{'scanned':2,'missing':1,'normalized':0})
        self.assertEqual(before,self.db.data['orders'])
        with patch('services.order_assignments.atomic',side_effect=fixture.memory_atomic):
            self.assertEqual(normalize_missing_assignments(self.db,True)['normalized'],1)
            self.assertEqual(normalize_missing_assignments(self.db,True)['normalized'],0)
        self.assertEqual(self.db.data['orders']['missing'],{**before['missing'],'doctorId':None})
        self.assertEqual(self.db.data['orders']['assigned'],before['assigned'])
        response=self.call('doctor-a','get','/orders')
        self.assertEqual({row['id'] for row in response.json},{'missing'})

    def test_normalization_never_overwrites_a_concurrent_assignment(self):
        self.db.data['orders']={'missing':{'patientId':'record-a'}}
        def assigned_before_transaction(db,operation):
            db.data['orders']['missing']['doctorId']='doctor-b'
            return fixture.memory_atomic(db,operation)
        with patch('services.order_assignments.atomic',side_effect=assigned_before_transaction):
            self.assertEqual(normalize_missing_assignments(self.db,True)['normalized'],0)
        self.assertEqual(self.db.data['orders']['missing']['doctorId'],'doctor-b')

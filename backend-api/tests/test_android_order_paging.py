"""Large native order windows, indexed patient selection and exact recovery; synthetic storage only."""
import hashlib
import unittest
from unittest.mock import patch
import test_phase1_access as access
from test_worklist_pages import Query


class DirectoryQuery(Query):
    def clone(self,**changes):
        values=dict(db=self.db,name=self.name,original=self.original,filters=self.filters,cap=self.cap,cursor=self.cursor,order=self.order)
        return DirectoryQuery(**(values|changes))
    def order_by(self,field):return self.clone(order=tuple(self.order or ())+ (field,))
    def start_after(self,cursor):return self.clone(cursor=(cursor['name_lowercase'],cursor['__name__'].id))
    def stream(self,transaction=None):
        def matches(row,field,op,value):
            own=row.get(field)
            if op=='==':return own==value
            if op=='in':return own in value
            if op=='>=':return own is not None and own>=value
            if op=='<=':return own is not None and own<=value
            raise AssertionError('Unsupported synthetic directory query')
        rows=[access.Snapshot(key,row) for key,row in self.db.data.get(self.name,{}).items() if all(matches(row,*rule) for rule in self.filters)]
        rows.sort(key=lambda snap:(snap.to_dict()['name_lowercase'],snap.id))
        if self.cursor:rows=[snap for snap in rows if (snap.to_dict()['name_lowercase'],snap.id)>self.cursor]
        return iter(rows if self.cap is None else rows[:self.cap])


class AndroidOrderPagingTests(unittest.TestCase):
    def setUp(self):
        access.Phase1AccessTests.setUp(self)
        original=self.db.collection
        dependency=patch.object(self.db,'collection',side_effect=lambda name:DirectoryQuery(self.db,name,original) if name=='patients' else Query(self.db,name,original))
        dependency.start();self.addCleanup(dependency.stop)
    call=access.Phase1AccessTests.call

    def test_all_orders_remain_reachable_after_10000_rows_and_200_pages(self):
        self.db.data['orders']={f'row-{i:05}':{'patientId':'record-a','doctorId':'doctor-a','type':'Imaging','status':'pending'} for i in range(10501)}
        self.db.data['orders']['another-doctor']={'patientId':'record-a','doctorId':'doctor-b','status':'pending'}
        cursor=None;count=0;pages=0;seen=set()
        for _ in range(230):
            query={'paging':'cursor','pageSize':50,'status':'pending',**({'cursor':cursor} if cursor else {})}
            response=self.call('doctor-a','get','/orders',query_string=query)
            self.assertEqual(response.status_code,200,response.json);body=response.json
            self.assertLessEqual(len(body['items']),50);self.assertLessEqual(body['scanned'],300)
            self.assertTrue(all(row.get('doctorId')=='doctor-a' for row in body['items']))
            count+=len(body['items']);pages+=1
            if not body['hasMore']:break
            cursor=body['nextCursor'];self.assertNotIn(cursor,seen);seen.add(cursor)
        else:self.fail('Order cursor did not terminate')
        self.assertEqual(count,10501);self.assertGreater(pages,200)

    def test_empty_filtered_page_continues_and_status_change_cannot_reuse_cursor(self):
        self.db.data['orders']={f'a-{i:04}':{'doctorId':'doctor-b','status':'pending'} for i in range(350)}
        self.db.data['orders']['z-own']={'doctorId':'doctor-a','patientId':'record-a','status':'pending'}
        first=self.call('doctor-a','get','/orders?paging=cursor&pageSize=50&status=pending').json
        self.assertEqual(first['items'],[]);self.assertTrue(first['hasMore'])
        next_page=self.call('doctor-a','get','/orders',query_string={'paging':'cursor','pageSize':50,'status':'pending','cursor':first['nextCursor']})
        self.assertEqual([row['id'] for row in next_page.json['items']],['z-own'])
        self.assertEqual(self.call('doctor-a','get','/orders',query_string={'paging':'cursor','status':'completed','cursor':first['nextCursor']}).status_code,400)

    def test_exact_retained_order_does_not_depend_on_list_position_or_unrelated_backlog(self):
        self.db.data['orders']={f'a-{i:05}':{'doctorId':'doctor-a','patientId':'record-a'} for i in range(10500)}
        key=hashlib.sha256(b'doctor-a:synthetic-order-key').hexdigest()
        self.db.data['orders'][key]={'doctorId':'doctor-a','patientId':'record-a','type':'Imaging','details':'Retained details','commandFingerprint':'private'}
        response=self.call('doctor-a','get','/orders/'+key)
        self.assertEqual(response.status_code,200,response.json);self.assertEqual(response.json['order']['id'],key);self.assertNotIn('commandFingerprint',response.json['order'])
        self.assertEqual(self.call('doctor-b','get','/orders/'+key).status_code,403)
        self.assertEqual(self.call('patient-b','get','/orders/'+key).status_code,403)
        self.assertEqual(self.call('doctor-a','get','/orders/missing-command').status_code,404)

    def patients(self):
        self.db.data['patients']={f'patient-{i:04}':{'name':f'Sample {i:04}','name_lowercase':f'sample {i:04}','directoryStatus':'active','directoryGender':'unknown','directoryVersion':3} for i in range(1250)}
        self.db.data.setdefault('operations',{})['directory']={'version':3}

    def test_indexed_selector_reaches_patient_beyond_legacy_budget_without_global_flag(self):
        self.patients()
        with patch.dict('os.environ',{'DIRECTORY_INDEXED':'false'}),patch('routes.patients.bounded_rows',side_effect=AssertionError('Native selector must not use legacy collection')):
            result=self.call('doctor-a','get','/patients/?directoryMode=indexed&paginate=true&pageSize=50&status=Active&search=sample%201249')
        self.assertEqual(result.status_code,200,result.json);self.assertEqual([row['id'] for row in result.json['patients']],['patient-1249']);self.assertEqual(result.json['searchMode'],'name-prefix')

    def test_selector_paging_and_changed_search_are_bound_to_exact_index_position(self):
        self.patients();params={'directoryMode':'indexed','paginate':'true','pageSize':50,'status':'Active','search':'sample'}
        first=self.call('doctor-a','get','/patients/',query_string=params)
        self.assertEqual(first.status_code,200,first.json);cursor=first.json['nextCursor']
        second=self.call('doctor-a','get','/patients/',query_string={**params,'startAfter':cursor})
        self.assertEqual(second.status_code,200,second.json);self.assertFalse({r['id'] for r in first.json['patients']} & {r['id'] for r in second.json['patients']})
        self.assertEqual(self.call('doctor-a','get','/patients/',query_string={**params,'startAfter':cursor,'search':'another'}).status_code,409)

    def test_unready_index_and_invalid_mode_never_fall_back_to_capped_selector(self):
        with patch.dict('os.environ',{'DIRECTORY_INDEXED':'false'}),patch('routes.patients.bounded_rows',side_effect=AssertionError('Do not fall back')):
            self.assertEqual(self.call('doctor-a','get','/patients/?directoryMode=indexed&paginate=true').status_code,503)
            self.assertEqual(self.call('doctor-a','get','/patients/?directoryMode=bad&paginate=true').status_code,400)
            self.assertEqual(self.call('doctor-a','get','/patients/?directoryMode=indexed').status_code,400)
        self.assertEqual(self.call('patient-a','get','/patients/?directoryMode=indexed&paginate=true').status_code,403)

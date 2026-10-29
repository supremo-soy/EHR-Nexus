"""Notification page ownership, stable ordering and bounded read regressions."""
import unittest
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
from unittest.mock import patch
import test_phase1_access as fixture


class OrderedQuery:
    """Synthetic query implementing the Firestore page contract, including ID ties."""
    def __init__(self, base, cap=None, cursor=None):
        self.base, self.cap, self.cursor = base, cap, cursor
    def document(self, key): return self.base.document(key)
    def where(self, **kwargs): return OrderedQuery(self.base.where(**kwargs), self.cap, self.cursor)
    def order_by(self, field, direction=None):
        if field not in ('timestamp', '__name__') or direction != 'DESCENDING':
            raise AssertionError('Pages require newest-first ordering and a stable ID tie-breaker')
        return self
    def limit(self, cap): return OrderedQuery(self.base, cap, self.cursor)
    def start_after(self, snapshot): return OrderedQuery(self.base, self.cap, snapshot)
    def stream(self):
        rows = [row for row in self.base.stream() if 'timestamp' in row.to_dict()]
        key = lambda row: (row.to_dict()['timestamp'], row.id)
        rows.sort(key=key, reverse=True)
        if self.cursor: rows = [row for row in rows if key(row) < key(self.cursor)]
        return iter(rows[:self.cap])


class NotificationPagingTests(unittest.TestCase):
    setUp = fixture.Phase1AccessTests.setUp
    call = fixture.Phase1AccessTests.call

    def seed(self, count):
        stamp = datetime(2026, 10, 24, tzinfo=timezone.utc)
        self.db.data['notifications'] = {f'n{i:04}': {'recipientId':'doctor-a', 'read':False,
            'timestamp':stamp + timedelta(seconds=i // 2)} for i in range(count)}
        self.db.data['notifications']['other-account'] = {'recipientId':'doctor-b', 'timestamp':stamp + timedelta(days=1)}
        self.patch = patch('routes.notifications.db', SimpleNamespace(collection=lambda name: OrderedQuery(self.db.collection(name))))
        self.patch.start(); self.addCleanup(self.patch.stop)

    def test_large_history_returns_recent_bounded_page_and_legacy_list(self):
        self.seed(1001)
        response = self.call('doctor-a','get','/notifications?pageSize=50')
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(len(response.json['notifications']),50)
        self.assertEqual(response.json['notifications'][0]['id'],'n1000')
        self.assertEqual(response.json['nextCursor'],'n0951')
        legacy = self.call('doctor-a','get','/notifications')
        self.assertEqual(legacy.status_code,200)
        self.assertEqual(len(legacy.json),200)
        self.assertEqual(legacy.json[0]['id'],'n1000')

    def test_cursor_pages_have_no_duplicates_and_cannot_read_another_account(self):
        self.seed(103)
        ids=[]; cursor=None
        while True:
            response=self.call('doctor-a','get','/notifications?pageSize=25'+('&cursor='+cursor if cursor else ''))
            self.assertEqual(response.status_code,200,response.json)
            ids.extend(row['id'] for row in response.json['notifications'])
            cursor=response.json['nextCursor']
            if not cursor: break
        self.assertEqual(len(ids),103);self.assertEqual(len(set(ids)),103)
        for query in ('cursor=other-account','cursor=missing','pageSize=0','pageSize=201','pageSize=abc'):
            response=self.call('doctor-a','get','/notifications?'+query)
            self.assertEqual(response.status_code,400,response.json)

    def test_missing_index_or_database_failure_is_visible_not_an_empty_inbox(self):
        self.seed(1)
        with patch.object(OrderedQuery,'stream',side_effect=RuntimeError('Synthetic database error')):
            self.assertEqual(self.call('doctor-a','get','/notifications?pageSize=50').status_code,503)

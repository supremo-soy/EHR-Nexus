"""Explicit simulated worker for legacy workflow fixtures, not production delivery."""
from unittest.mock import patch


def drain(db):
    from test_worklist_pages import Query
    from services import workflow_notifications as workflow
    from services import appointment_notification_outbox as appointments
    original = db.collection
    with patch.object(db, 'collection', side_effect=lambda name: Query(db, name, original)):
        for _ in range(200):
            pending = [(workflow, key) for key, row in db.data.get(workflow.COLLECTION, {}).items() if row.get('state') == 'pending']
            pending += [(appointments, key) for key, row in db.data.get(appointments.COLLECTION, {}).items()
                        if row.get('state') == 'pending' and row.get('origin') == 'workflow']
            if not pending:
                return
            for module, key in pending:
                if not module.deliver_page(db, key):
                    raise AssertionError('Fixture notification job did not progress; inspect retry state')
        raise AssertionError('Fixture notification delivery exceeded its test budget')

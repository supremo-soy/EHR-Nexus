"""Clinic-local target dates, turnaround metrics and transactional app notifications."""
from datetime import date, datetime, timedelta
import hashlib
from services.clinical_contract import CLINIC_TZ, ClinicalError, read
from services.consultation_history import history_date
from services.patient_identity import record_ids

def default_due(now):
    day = now.astimezone(CLINIC_TZ).date()
    remaining = 3
    while remaining:
        day += timedelta(days=1)
        if day.weekday() < 5: remaining -= 1
    return day.isoformat()

def due_date(value):
    try:
        if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value: raise ValueError()
        return value
    except ValueError:
        raise ClinicalError('Target date must be a valid YYYY-MM-DD date')

def tracking(row, now=None):
    now = now or datetime.now(CLINIC_TZ)
    started = history_date(row.get('created_at'))
    closed = history_date(row.get('closedAt') or row.get('releasedAt'))
    target = None
    try: target = date.fromisoformat(row.get('dueDate', ''))
    except (ValueError, TypeError): pass
    terminal = row.get('status') in ('Released', 'Declined')
    elapsed = ((closed if terminal and closed else now) - started).total_seconds() / 3600 if started else None
    if elapsed is not None and elapsed < 0: elapsed = None
    return {'overdue': bool(target and not terminal and now.astimezone(CLINIC_TZ).date() > target),
            'lateCompletion': bool(target and closed and closed.date() > target),
            'elapsedHours': round(elapsed, 1) if elapsed is not None else None,
            'turnaroundHours': round(elapsed, 1) if terminal and closed and elapsed is not None else None}

def limited(query, tx):
    rows = list(query.limit(101).stream(transaction=tx))
    if len(rows) > 100: raise ClinicalError('Notification recipients need administrative review', 503)
    return rows

def notification_plan(db, tx, row, key, revision, event):
    from services.workflow_notifications import prepare
    return prepare('request', row, key, revision, event)


def write_notifications(db, tx, plan):
    from services.workflow_notifications import write_plan
    write_plan(db, tx, plan)

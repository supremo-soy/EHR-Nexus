"""Offline, deidentified pilot accounting. Never connects to clinic services."""
from datetime import datetime, timezone, timedelta
import math
import re

TASKS = {
    'Doctor': ['review-document', 'save-and-sign', 'draft-conflict'],
    'Secretary': ['approve-appointment', 'payment-exception', 'document-intake'],
    'Patient': ['request-appointment', 'sandbox-payment', 'upload-document', 'view-signed-record'],
    'Administrator': ['account-access', 'audit-review', 'restore-check'],
}
COUNTERS = ('taskFailures', 'reconciliationExceptions', 'failedSaves', 'duplicateAttempts', 'supportIncidents')


def instant(value):
    if not isinstance(value, str):
        raise ValueError('A timezone-aware timestamp is required')
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None:
        raise ValueError('A timezone-aware timestamp is required')
    return result.astimezone(timezone.utc)


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def pilot_template(candidate_hash):
    return {
        'schemaVersion': 1, 'candidateHash': candidate_hash, 'mode': 'actual-observed-pilot',
        'plan': {'approvedBy': None, 'approvedAt': None, 'sampleDesignReviewedBy': None,
                 'sampleSizeRationale': None, 'minimumTaskAttempts': None,
                 'minimumParticipants': {role: None for role in TASKS},
                 'owners': {role: None for role in TASKS}, 'followUpOwner': None,
                 'followUpAt': None, 'rollbackProcedureEvidenceId': None,
                 'trainingEvidenceIds': [], 'scheduledServiceWindows': []},
        'startedAt': None, 'endedAt': None, 'tasks': [], 'availability': [],
        'counters': {key: None for key in COUNTERS}, 'incidents': [],
        'review': {'reviewedBy': None, 'reviewedAt': None, 'decision': None},
    }


def assess_pilot(data, candidate_hash, now=None):
    """Require actual reviewed observations; missing/unknown samples never mean uptime."""
    now = now or datetime.now(timezone.utc)
    issues = []
    if not isinstance(data, dict):
        return {'passed': False, 'issues': ['Pilot evidence is missing'], 'metrics': {}}
    if set(data) != {'schemaVersion', 'candidateHash', 'mode', 'plan', 'startedAt', 'endedAt',
                     'tasks', 'availability', 'counters', 'incidents', 'review'}:
        issues.append('Pilot fields differ from the deidentified schema; do not include patient data')
    if data.get('schemaVersion') != 1 or data.get('candidateHash') != candidate_hash:
        issues.append('Pilot must bind the exact candidate')
    if data.get('mode') != 'actual-observed-pilot':
        issues.append('Synthetic or planned observations cannot establish pilot acceptance')
    plan = data.get('plan') or {}
    required_plan = {'approvedBy', 'approvedAt', 'sampleDesignReviewedBy', 'sampleSizeRationale',
                     'minimumTaskAttempts', 'minimumParticipants', 'owners', 'followUpOwner',
                     'followUpAt', 'rollbackProcedureEvidenceId', 'trainingEvidenceIds', 'scheduledServiceWindows'}
    if set(plan) != required_plan:
        issues.append('Pilot plan is incomplete or contains unrecognized fields')
    for key in ('approvedBy', 'sampleDesignReviewedBy', 'sampleSizeRationale', 'followUpOwner',
                'rollbackProcedureEvidenceId'):
        if not isinstance(plan.get(key), str) or not plan[key].strip():
            issues.append('Pilot plan requires ' + key)
    if set(plan.get('owners') or {}) != set(TASKS) or any(not x for x in (plan.get('owners') or {}).values()):
        issues.append('Doctor, Secretary, Patient and Administrator owners are required')
    if set(plan.get('minimumParticipants') or {}) != set(TASKS):
        issues.append('Participant sample plan must cover exactly the four supported roles')
    if not isinstance(plan.get('trainingEvidenceIds'), list) or not plan['trainingEvidenceIds']:
        issues.append('Pilot training evidence is required')
    start = end = None
    try:
        start, end = instant(data['startedAt']), instant(data['endedAt'])
        approved = instant(plan['approvedAt'])
        follow_up = instant(plan['followUpAt'])
        if not approved <= start < end <= now or end - start < timedelta(days=14) or follow_up < end:
            raise ValueError()
    except (ValueError, KeyError, TypeError):
        issues.append('Plan approval must precede at least 14 elapsed days; end/review cannot be in the future')
    tasks = data.get('tasks') or []
    task_ids, participants, covered = set(), {role: set() for role in TASKS}, set()
    unassisted = 0
    for task in tasks:
        if not isinstance(task, dict) or set(task) != {'id', 'participant', 'role', 'task', 'at', 'completed',
                'assisted', 'identityConfusion', 'stateMisunderstood'}:
            issues.append('Every task requires the exact deidentified task schema'); continue
        if not isinstance(task['id'], str) or not re.fullmatch('[a-z0-9][a-z0-9-]{1,63}', task['id']) or task['id'] in task_ids:
            issues.append('Task IDs must be unique')
        task_ids.add(task['id'])
        role = task['role']
        if role not in TASKS or task['task'] not in TASKS[role] or not isinstance(task['participant'], str) or not re.fullmatch('[a-z0-9][a-z0-9-]{1,63}', task['participant']):
            issues.append('Task role, task type or deidentified participant is invalid'); continue
        if any(type(task[key]) is not bool for key in ('completed', 'assisted', 'identityConfusion', 'stateMisunderstood')):
            issues.append('Task outcomes must be explicit booleans, never missing assumptions'); continue
        try:
            if start is None or end is None or not start <= instant(task['at']) <= end: raise ValueError()
        except (ValueError, TypeError):
            issues.append('Task observation falls outside the pilot')
        participants[role].add(task['participant']); covered.add((role, task['task']))
        unassisted += task['completed'] and not task['assisted']
        if task['identityConfusion'] or task['stateMisunderstood']:
            issues.append('Patient identity confusion or saved/paid/signed-state misunderstanding requires resolution and retest')
    minimum = plan.get('minimumTaskAttempts')
    if type(minimum) is not int or minimum <= 0 or len(tasks) < minimum:
        issues.append('Reviewed task sample size has not been met')
    for role, required in TASKS.items():
        minimum = (plan.get('minimumParticipants') or {}).get(role)
        if type(minimum) is not int or minimum <= 0 or len(participants[role]) < minimum:
            issues.append('Reviewed participant coverage is missing for ' + role)
        if any((role, task) not in covered for task in required):
            issues.append('Required task coverage is missing for ' + role)
    completion = unassisted / len(tasks) if tasks else None
    if completion is None or completion < .95:
        issues.append('Unassisted task completion is below 95% or unavailable')
    windows = plan.get('scheduledServiceWindows') or []
    expected_seconds, previous_end, window_ids = 0, None, set()
    measurements = data.get('availability') or []
    by_window = {}
    for row in measurements:
        if not isinstance(row, dict) or set(row) != {'windowId', 'healthySeconds', 'unhealthySeconds', 'unknownSeconds', 'externalObserver'}:
            issues.append('Availability requires external observations with an explicit unknown duration'); continue
        if row['windowId'] in by_window: issues.append('Availability windows cannot be counted twice')
        by_window[row['windowId']] = row
    healthy = unhealthy = unknown = 0
    if not windows: issues.append('Preapproved clinic-service observation windows are required')
    for window in windows:
        try:
            if set(window) != {'id', 'start', 'end'} or not isinstance(window['id'], str) or window['id'] in window_ids: raise ValueError()
            left, right = instant(window['start']), instant(window['end'])
            if start is None or end is None or not start <= left < right <= end or previous_end and left < previous_end: raise ValueError()
            previous_end = right; seconds = (right-left).total_seconds(); expected_seconds += seconds
            window_ids.add(window['id'])
            row = by_window.get(window['id'])
            if not row or not row['externalObserver'] or any(not number(row[k]) or row[k] < 0 for k in ('healthySeconds', 'unhealthySeconds', 'unknownSeconds')): raise ValueError()
            if abs(sum(row[k] for k in ('healthySeconds', 'unhealthySeconds', 'unknownSeconds'))-seconds) > .001: raise ValueError()
            healthy += row['healthySeconds']; unhealthy += row['unhealthySeconds']; unknown += row['unknownSeconds']
        except (KeyError, TypeError, ValueError):
            issues.append('Service windows must be unique, ordered, nonoverlapping and completely observed')
    if set(by_window) != window_ids: issues.append('Availability measurements do not match the preapproved windows')
    availability = healthy / expected_seconds if expected_seconds > 0 else None
    if unknown or availability is None or availability < .995:
        issues.append('External clinic-hours availability is below 99.5%, unknown or unavailable')
    counters = data.get('counters') or {}
    if set(counters) != set(COUNTERS) or any(type(counters.get(k)) is not int or counters[k] < 0 for k in COUNTERS):
        issues.append('Failure, reconciliation, save, duplicate and support counters must all be measured')
    elif counters['taskFailures'] < sum(x.get('completed') is False for x in tasks if isinstance(x, dict)):
        issues.append('Failure counters understate recorded failed tasks')
    incidents = data.get('incidents')
    if not isinstance(incidents, list): issues.append('An explicit incident register is required')
    else:
        incident_ids = set()
        for row in incidents:
            if not isinstance(row, dict) or set(row) != {'id', 'severity', 'observedAt', 'resolvedAt', 'resolved', 'retestEvidenceId'} or not row['id'] or row['id'] in incident_ids or row.get('severity') not in ('critical', 'high', 'medium', 'low'):
                issues.append('Incident records are invalid'); continue
            incident_ids.add(row['id'])
            try:
                if start is None or end is None or not start <= instant(row['observedAt']) <= end: raise ValueError()
                if row['resolved'] and not instant(row['observedAt']) <= instant(row['resolvedAt']) <= now: raise ValueError()
            except (ValueError, TypeError): issues.append('Incident/resolution timestamps are invalid')
            if type(row['resolved']) is not bool or row['severity'] in ('critical', 'high') and (not row['resolved'] or not row['retestEvidenceId']):
                issues.append('Critical/high incidents must be resolved and independently retested')
    review = data.get('review') or {}
    try:
        if set(review) != {'reviewedBy', 'reviewedAt', 'decision'} or not review['reviewedBy'] or review['decision'] != 'accepted-for-local-supervised-scope' or end is None or not end <= instant(review['reviewedAt']) <= now: raise ValueError()
    except (ValueError, TypeError, KeyError): issues.append('A named post-pilot review of this limited scope is required')
    return {'passed': not issues, 'issues': sorted(set(issues)), 'metrics': {
        'taskAttempts': len(tasks), 'unassistedCompletions': unassisted, 'unassistedRate': completion,
        'participantsByRole': {role:len(ids) for role, ids in participants.items()},
        'scheduledServiceSeconds': expected_seconds, 'healthySeconds': healthy,
        'unhealthySeconds': unhealthy, 'unknownSeconds': unknown, 'availability': availability,
        'counters': {key:counters.get(key) for key in COUNTERS},
    }}

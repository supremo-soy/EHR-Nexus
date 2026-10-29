"""Normalize missing legacy assignment fields without inventing a doctor."""
from services.clinical_contract import atomic, read
from firebase_admin import firestore


def normalize_missing_assignments(db, apply=False):
    counts = {'scanned':0, 'missing':0, 'normalized':0}
    for snapshot in db.collection('orders').select(['doctorId']).stream():
        counts['scanned'] += 1
        if 'doctorId' in snapshot.to_dict():
            continue
        counts['missing'] += 1
        if not apply:
            continue
        ref = db.collection('orders').document(snapshot.id)
        def normalize(tx):
            current = read(ref, tx)
            if not current.exists or 'doctorId' in current.to_dict():
                return False
            tx.update(ref, {'doctorId':None})
            tx.create(db.collection('auditLogs').document(), {
                'action':'NORMALIZE_ORDER_ASSIGNMENT','role':'System',
                'resource':ref.path,'reason':'missing_assignment_to_explicit_null',
                'timestamp':firestore.SERVER_TIMESTAMP})
            return True
        counts['normalized'] += int(atomic(db, normalize))
    return counts

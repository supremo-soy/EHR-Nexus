"""Isolated real API/Auth/Firestore journey server. Never import into production.

Only emulator demo data is reset. Provider transport and OCR recognition can be
simulated here; production token verification and business routes remain real.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if (os.environ.get('FIRESTORE_EMULATOR_HOST') != '127.0.0.1:48089'
        or os.environ.get('FIREBASE_AUTH_EMULATOR_HOST') != '127.0.0.1:19098'
        or os.environ.get('GCLOUD_PROJECT') != 'demo-ehr-nexus'
        or os.environ.get('EHR_QUALITY_FIXTURE') != 'synthetic-only'):
    raise RuntimeError('Quality server requires the dedicated loopback emulators and demo project')

# Explicitly override sensitive/deployment flags before app's dotenv loading.
os.environ.update(APP_ENV='development', FIREBASE_SERVICE_ACCOUNT_KEY_PATH='',
    INTERNAL_AI_SECRET='quality-synthetic-internal', INTERNAL_AI_SECRET_FILE='',
    AI_SERVICE_URL='http://127.0.0.1:5599',
    RATELIMIT_STORAGE_URI='memory://', DIRECTORY_INDEXED='false', DASHBOARD_MATERIALIZED='false',
    MAINTENANCE_MODE='false', PAYMENTS_MODE='sandbox', PAYMENTS_SANDBOX_ENABLED='true',
    PAYMONGO_SECRET_KEY='sk_test_synthetic', PAYMONGO_PUBLIC_KEY='pk_test_synthetic',
    PAYMONGO_WEBHOOK_SECRET='whsk_' + 'quality_synthetic', PAYMENTS_RETURN_ORIGIN='http://127.0.0.1:5189',
    UPLOAD_FOLDER=str(ROOT / '.cache/quality/uploads'), ALLOWED_ORIGINS='http://127.0.0.1:5189')
sys.path.insert(0,str(ROOT/'backend-api'))
import firebase_admin
from firebase_admin import credentials,firestore,auth
from google.auth.credentials import AnonymousCredentials
class EmulatorCredential(credentials.Base):
    def get_credential(self): return AnonymousCredentials()
firebase_admin.initialize_app(EmulatorCredential(),{'projectId':'demo-ehr-nexus'})
from app import app,limiter
from flask import request,jsonify
from services import paymongo_checkout as provider
from datetime import datetime,timedelta,timezone
import copy,hashlib,hmac,json,time,urllib.request
db=firestore.client()
from services import upload_clearance as clearance
# Captured dependency only in this guarded emulator fixture. Actual antivirus
# acceptance is a separate explicit check_upload_scanner.py operation.
clearance.scan=lambda path:{'verdict':'clean','engine':'Synthetic journey scanner','engineVersion':'fixture-v1','signatureVersion':'synthetic','signatureUpdatedAt':datetime.now(timezone.utc)}
clearance.start_scan_worker(db)
limiter.enabled=False
sessions={}
captured_mail=[]
stale_action={'armed':False}
from utils import auth as route_auth
from services import access_security
from types import SimpleNamespace
from unittest.mock import patch
original_recent_sign_in=route_auth.recent_sign_in
def recent_clock_fixture(actor):
    if stale_action['armed'] and request.method=='POST' and request.path=='/api/v1/admin/users':
        stale_action['armed']=False
        # Age only the production recent-auth clock for this action. Session
        # generations and Firebase token verification remain untouched.
        with patch.object(access_security,'time',SimpleNamespace(time=lambda:time.time()+600)):
            return original_recent_sign_in(actor)
    return original_recent_sign_in(actor)
route_auth.recent_sign_in=recent_clock_fixture

@app.post('/__quality/stale-action')
def stale_action_fixture():
    stale_action['armed']=True
    return jsonify(armed=True,syntheticClock=True)
from services import invitation_mail
invitation_mail.configuration=lambda:{'origin':'http://127.0.0.1:5189'}
invitation_mail.send_invitation=lambda recipient,link,activation:captured_mail.append({'recipient':recipient,'link':link,'activation':activation})

@app.get('/__quality/mail')
def mail_fixture():
    # Captured synthetic inbox only, behind this file's emulator + loopback guards.
    return jsonify(messages=captured_mail)
def create_checkout(attempt,quote):
    sid='cs_quality_'+attempt[:20]
    sessions[sid]={'id':sid,'type':'checkout_session','attributes':{'livemode':False,'status':'active',
        'reference_number':attempt,'checkout_url':'https://checkout.paymongo.com/'+sid,'payments':[]}}
    return copy.deepcopy(sessions[sid])
provider.create_checkout=create_checkout
provider.get_checkout=lambda sid:copy.deepcopy(sessions[sid])
def get_payment(payment_id):
    for session in sessions.values():
        for payment in session['attributes'].get('payments',[]):
            if payment['id']==payment_id:return copy.deepcopy(payment)
    raise RuntimeError('Synthetic payment not found')
provider.get_payment=get_payment
def expire(sid):
    sessions[sid]['attributes']['status']='expired'
    return copy.deepcopy(sessions[sid])
provider.expire_checkout=expire
# Any unexpected outbound payment operation fails, never uses workspace secrets.
provider.provider_request=lambda *a,**kw:(_ for _ in ()).throw(RuntimeError('Provider operation not simulated'))

@app.before_request
def fixture_loopback():
    if request.remote_addr not in ('127.0.0.1','::1'): return jsonify(message='Loopback only'),403

@app.post('/__quality/reset')
def reset():
    for host,path in [('127.0.0.1:48089','/emulator/v1/projects/demo-ehr-nexus/databases/(default)/documents'),
                      ('127.0.0.1:19098','/emulator/v1/projects/demo-ehr-nexus/accounts')]:
        urllib.request.urlopen(urllib.request.Request('http://'+host+path,method='DELETE'),timeout=45).close()
    sessions.clear()
    captured_mail.clear()
    stale_action['armed']=False
    for uid,role in [('doctor','Doctor'),('secretary','Secretary'),('patient','Patient'),('other','Patient'),('admin','Administrator')]:
        email=uid+'@quality.example.test'
        auth.create_user(uid=uid,email=email,password='Quality-Test-123!')
        auth.set_custom_user_claims(uid,{'role':role})
        row={'role':role,'name':'Quality '+role,'email':email,'isActive':True,'f_name':'Quality','l_name':role}
        if role=='Patient':row['patientId']='p' if uid=='patient' else 'q'
        if role=='Doctor':row.update(clinic='General Clinic',specialty='General Practice',availability={'workingDays':['Monday','Tuesday','Wednesday','Thursday','Friday'],'startTime':'09:00','endTime':'17:00'})
        db.collection('users').document(uid).set(row)
    for pid,uid in [('p','patient'),('q','other')]:
        db.collection('patients').document(pid).set({'uid':uid,'name':'Quality Patient' if pid=='p' else 'Other Patient','f_name':'Quality','l_name':'Patient','dob':'1990-01-01','gender':'male','sexAtBirth':'male','allergyStatus':'none_known','allergies':[],'status':'Active','directoryStatus':'active','directoryVersion':3,'name_lowercase':'quality patient','revision':0})
    if (request.get_json(silent=True) or {}).get('longNames') is True:
        name='Synthetic Patient With A Very Long Registered Name For Responsive Layout Review'
        db.collection('patients').document('p').update({'name':name,'name_lowercase':name.lower()})
    db.collection('orders').document('quality-lab-order').set({'patientId':'p','doctorId':'doctor','type':'Laboratory Request','details':'Quality CBC','status':'pending','date':datetime.now(timezone.utc).date().isoformat()})
    # Linked synthetic prediction fixture: exercises feedback provenance, not AI accuracy.
    db.collection('tasks').document('quality-prediction').set({'ownerId':'doctor','patientId':'p','status':'SUCCESS','result':[{'condition':'Consider: Quality fixture','predictionId':'quality-prediction-id','contextHash':'quality-context','provenance':{'engineVersion':'3.3.0','modelVersion':None}}]})
    from reportlab.pdfgen import canvas
    path=ROOT/'.cache/quality/report.pdf';path.parent.mkdir(parents=True,exist_ok=True)
    pdf=canvas.Canvas(str(path));pdf.drawString(72,760,'Quality Patient - synthetic laboratory report')
    pdf.drawString(72,730,'White Blood Cell 8.2 K/uL 4-11');pdf.save()
    day=datetime.now(timezone(timedelta(hours=8))).date()+timedelta(days=14)
    day+=timedelta(days=(7-day.weekday())%7)
    return jsonify(date=day.isoformat(),patientId='p',doctorId='doctor')

@app.get('/__quality/state')
def state():
    collections=['appointments','consultations','orders','medications','laboratory','appointment_payments','appointment_payment_attempts','requests','auditLogs','ai_feedback_logs','users']
    result={}
    for collection in collections:
        result[collection]=[{**snap.to_dict(),'id':snap.id} for snap in db.collection(collection).limit(100).stream()]
    # Fixtures never include credentials or real account data; omit password/session metadata.
    result['users']=[{k:r.get(k) for k in ('id','role','name','isActive','patientId')} for r in result['users']]
    return jsonify(result)

@app.post('/__quality/monitor')
def monitor_fixture():
    from services.operational_monitoring import publish
    at=datetime.now(timezone.utc)
    down=(request.get_json(silent=True) or {}).get('workerDown') is True
    publish(db,{'checkedAt':at.isoformat(),'readiness':{'database':True,'worker':not down,'rateLimiter':True,'uploadStorage':True,'ai':True},
                'queue':{'olderThan60Seconds':0,'expiredLeases':0,'failedLast15Minutes':0},'freePercent':80,'lastVerifiedBackupAt':at.isoformat()})
    return jsonify(recorded=True,synthetic=True)

@app.post('/__quality/pay')
def pay():
    aid=request.get_json()['appointmentId'];row=db.collection('appointments').document(aid).get().to_dict()
    attempt=db.collection('appointment_payment_attempts').document(row['checkoutAttemptId']).get().to_dict()
    sid=attempt['sessionId'];session=sessions[sid]
    session['attributes']['payments']=[{'id':'pay_quality_'+aid,'attributes':{'status':'paid','amount':attempt['feeQuote']['amountMinor'],'currency':'PHP','livemode':False,'source':{'type':'gcash'},'paid_at':int(time.time())}}]
    if request.get_json().get('deferCallback'):
        return jsonify(providerPaid=True,callbackDelivered=False)
    raw=json.dumps({'data':{'attributes':{'type':'checkout_session.payment.paid','livemode':False,'data':{'id':sid}}}}).encode()
    stamp=str(int(time.time()));sig=hmac.new(b'whsk_' + b'quality_synthetic',stamp.encode()+b'.'+raw,hashlib.sha256).hexdigest()
    # Deliver to the real signature/provider-verification route, not a paid-state shortcut.
    with app.test_client() as client:
        response=client.post('/api/v1/payments/webhook',data=raw,content_type='application/json',headers={'Paymongo-Signature':f't={stamp},te={sig},li='})
    return response.get_data(),response.status_code,{'Content-Type':'application/json'}

@app.post('/__quality/read-documents')
def read_documents():
    from services.task_queue import DurableTaskQueue
    from services.document_processing import read_saved_document
    queue=DurableTaskQueue(db);finished=[]
    for snap in db.collection('tasks').limit(30).stream():
        if snap.to_dict().get('kind')!='lab-read':continue
        job=queue.claim(snap.id)
        if job:
            queue.finish(job,read_saved_document(job['args'][0]));finished.append(snap.id)
    return jsonify(finished=finished)

if __name__=='__main__':app.run(host='127.0.0.1',port=5509,debug=False,use_reloader=False,threaded=True)

"""Normalize errors on the original Flask response to preserve CORS/status."""
from flask import g,jsonify,current_app
from clinical_core.error_safety import generic_message,safe_expected
import re

def expected_error(error):
    response=jsonify(status='error',message=safe_expected(str(error),error.status))
    response.status_code=error.status
    if isinstance(getattr(error,'code',None),str) and re.fullmatch('[A-Z][A-Z0-9_]{0,79}',error.code):
        response.set_data(current_app.json.dumps({'status':'error','message':safe_expected(str(error),error.status),'code':error.code}))
        if error.code.startswith('SESSION_'):response.headers['X-Application-Session']=error.code
    g.reviewed_error_response=response
    return response

def normalize_error(response):
    if response.status_code<400:return response
    status=response.status_code
    data=response.get_json(silent=True) if response.is_json else {}
    data=data if isinstance(data,dict) else {}
    reviewed=getattr(g,'reviewed_error_response',None) is response
    message=generic_message(status) if status==500 or status>=500 and not reviewed else safe_expected(data.get('message'),status)
    payload={'status':'error','message':message,'requestId':getattr(g,'request_id','')}
    code=data.get('code')
    if type(code) is int and code==status or isinstance(code,str) and re.fullmatch('[A-Z][A-Z0-9_]{0,79}',code):payload['code']=code
    recovery=data.get('recoveryId')
    if isinstance(recovery,str) and re.fullmatch('[a-f0-9]{32}',recovery):payload['recoveryId']=recovery
    response.set_data(current_app.json.dumps(payload));response.content_type='application/json'
    return response

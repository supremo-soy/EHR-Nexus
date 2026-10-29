"""Explicit deidentified evaluation transport; no redirect, retry or secret in reports."""
import json
from urllib.parse import urlsplit
from urllib.request import Request,build_opener,HTTPRedirectHandler

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def remote_predictor(origin, secret):
    parts=urlsplit(origin)
    if (parts.scheme not in ('http','https') or not parts.hostname or parts.username or parts.password or
            parts.path not in ('','/') or parts.query or parts.fragment or
            parts.scheme=='http' and parts.hostname not in ('127.0.0.1','localhost','::1')):
        raise ValueError('Parity target requires HTTPS or loopback HTTP, without credentials/path/query')
    if not isinstance(secret,str) or len(secret.strip())<32:raise ValueError('A restricted internal secret file is required')
    def predict(patient,history,current):
        try:
            request=Request(origin.rstrip('/')+'/api/v1/ai/correlate',
                data=json.dumps({'patient':patient,'history':history,'current':current},allow_nan=False).encode(),
                headers={'Content-Type':'application/json','X-Internal-Secret':secret.strip()},method='POST')
            with build_opener(NoRedirect()).open(request,timeout=15) as response:
                raw=response.read(2*1024*1024+1)
                if len(raw)>2*1024*1024:raise ValueError('Response limit')
                resource=json.loads(raw)
                if response.status!=200 or resource.get('status')!='success':raise ValueError('Incomplete parity response')
                from . import CONTRACT_VERSION
                if resource.get('contractVersion')!=CONTRACT_VERSION:raise ValueError('Contract mismatch')
                return resource['correlations']
        except Exception:
            raise ValueError('Remote parity evaluation did not complete; no partial evidence was accepted') from None
    return predict

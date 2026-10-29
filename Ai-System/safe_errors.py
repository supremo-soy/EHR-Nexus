"""ASGI error boundary with no request-body/validation-input echoes."""
import logging
from starlette.responses import JSONResponse
from starlette.exceptions import HTTPException
from fastapi.exceptions import RequestValidationError
from clinical_core.error_safety import request_id,generic_message,safe_expected

def envelope(status,identity,message=None):
    message=message or generic_message(status)
    return {'status':'error','message':message,'detail':message,'requestId':identity}

class SafeErrors:
    def __init__(self,app):self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type']!='http':return await self.app(scope,receive,send)
        headers=dict(scope.get('headers',[]));identity=request_id(headers.get(b'x-request-id',b'').decode('ascii',errors='ignore'))
        scope.setdefault('state',{})['request_id']=identity
        started=False;status=500
        async def public_send(message):
            nonlocal started,status
            if message['type']=='http.response.start':
                started=True
                status=message['status']
                message['headers']=[(k,v) for k,v in message.get('headers',[]) if k.lower() not in (b'x-request-id',b'cache-control')]+[(b'x-request-id',identity.encode()),(b'cache-control',b'no-store')]
            await send(message)
        try:await self.app(scope,receive,public_send)
        except Exception as error:
            logging.getLogger('operations').error('ai_request_failed exception_type=%s request_id=%s',type(error).__name__,identity)
            if not started:await JSONResponse(envelope(500,identity),status_code=500)(scope,receive,public_send)
        finally:
            logging.getLogger('operations').info('ai_request_completed status=%s request_id=%s',status,identity)

def install(app):
    app.add_middleware(SafeErrors)
    @app.exception_handler(RequestValidationError)
    async def validation(request,error):
        return JSONResponse(envelope(422,request.state.request_id),status_code=422)
    @app.exception_handler(HTTPException)
    async def http_error(request,error):
        if error.status_code>=500:
            logging.getLogger('operations').error('ai_request_failed status=%s exception_type=%s request_id=%s',error.status_code,type(error.__cause__ or error).__name__,request.state.request_id)
        message=safe_expected(error.detail,error.status_code) if error.status_code<500 else generic_message(error.status_code)
        return JSONResponse(envelope(error.status_code,request.state.request_id,message),status_code=error.status_code,
            headers={k:v for k,v in (error.headers or {}).items() if k.lower() in ('retry-after','www-authenticate')})

"""Redact HTTP targets in access records; retain logging, levels and statuses."""
import logging
import re

class RedactRequestTarget(logging.Filter):
    def filter(self,record):
        message=record.getMessage()
        if re.search(r'Bad request (?:syntax|version)',message,re.I):
            record.msg='http_access malformed_request status=400';record.args=()
        elif re.search(r'\sHTTP/[0-9.]',message):
            def replace(match):
                method=match[1] if match[1] in ('GET','HEAD','POST','PUT','PATCH','DELETE','OPTIONS','CONNECT','TRACE') else 'OTHER'
                return method+' [request-target-redacted] HTTP/'+match[2]
            cleaned=re.sub(r'(?<=\")([^\s\"]+)\s+.*\s+HTTP/([0-9.]+)',replace,message,flags=re.S)
            record.msg=cleaned;record.args=()
        return True

def install_access_redaction():
    for name in ('werkzeug','uvicorn.access','gunicorn.access'):
        logger=logging.getLogger(name)
        if not any(isinstance(f,RedactRequestTarget) for f in logger.filters):logger.addFilter(RedactRequestTarget())

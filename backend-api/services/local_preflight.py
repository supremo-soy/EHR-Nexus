"""Read-only local configuration checks. Results never contain configured values."""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
from services.payment_setup import validate_payment_environment


def inspect_configuration(env, root):
    root=Path(root);checks={};warnings=[]
    checks['environment'] = env.get('APP_ENV','development') in ('development','test')
    checks['booleanFlags'] = all(env.get(k,'false') in ('true','false') for k in ('DIRECTORY_INDEXED','DASHBOARD_MATERIALIZED','MAINTENANCE_MODE','PAYMENTS_SANDBOX_ENABLED','CLINICAL_ML_ENABLED'))
    try: checks['readBudget']=1<=int(env.get('LEGACY_QUERY_LIMIT','1000'))<=5000
    except (ValueError,TypeError): checks['readBudget']=False
    try:
        validate_payment_environment(env);checks['paymentEnvironment']=True
    except (RuntimeError,ValueError): checks['paymentEnvironment']=False
    emulator=env.get('FIRESTORE_EMULATOR_HOST')
    project=env.get('GCLOUD_PROJECT',env.get('GOOGLE_CLOUD_PROJECT',''))
    if emulator:
        checks['databaseEnvironment'] = emulator.startswith(('127.0.0.1:','localhost:')) and project.startswith('demo-')
    elif env.get('FIREBASE_SERVICE_ACCOUNT_KEY_PATH'):
        try:
            path=Path(env['FIREBASE_SERVICE_ACCOUNT_KEY_PATH']);path=path if path.is_absolute() else root/'backend-api'/path
            if path.stat().st_size>64*1024:raise ValueError()
            row=json.loads(path.read_text(encoding='utf-8'))
            checks['databaseEnvironment']=isinstance(row,dict) and row.get('type')=='service_account' and bool(row.get('project_id')) and bool(row.get('private_key'))
        except (OSError,ValueError,TypeError):checks['databaseEnvironment']=False
    else:
        checks['databaseEnvironment']=bool(project);warnings.append('ADC credentials require a separate authenticated runtime check.')
    auth_emulator=env.get('FIREBASE_AUTH_EMULATOR_HOST')
    checks['authEnvironment']=not auth_emulator or bool(emulator and auth_emulator.startswith(('127.0.0.1:','localhost:')) and project.startswith('demo-'))
    folder=Path(env.get('UPLOAD_FOLDER') or root/'backend-api/uploads')
    checks['uploadDirectory']=folder.is_dir() and not folder.is_symlink() and os.access(folder,os.W_OK)
    try:
        url=urlsplit(env.get('AI_SERVICE_URL','http://127.0.0.1:5001'))
        checks['aiOrigin']=url.scheme in ('http','https') and bool(url.hostname) and not url.username and not url.password and url.path in ('','/') and not url.query and not url.fragment and url.port!=0
    except ValueError:checks['aiOrigin']=False
    try:
        secret=env.get('INTERNAL_AI_SECRET','')
        if env.get('INTERNAL_AI_SECRET_FILE'):
            path=Path(env['INTERNAL_AI_SECRET_FILE'])
            if path.stat().st_size>4096:raise ValueError()
            secret=path.read_text(encoding='utf-8').strip()
        checks['internalAuthentication']=bool(secret)
        if secret and len(secret)<32:warnings.append('Use a separate random internal AI secret of at least 32 characters.')
    except (OSError,ValueError):checks['internalAuthentication']=False
    for name in ('backend-api/requirements.lock.txt','Ai-System/requirements.lock.txt','firestore.rules','firestore.indexes.json','Ai-System/models/MODEL_CARD.json'):
        checks['artifact:'+name]=(root/name).is_file()
    try:
        card=json.loads((root/'Ai-System/models/MODEL_CARD.json').read_text())
        from clinical_core import ENGINE_VERSION
        checks['modelVersion']=card.get('engineVersion')==ENGINE_VERSION
        warnings.append('Clinical ML approval must still pass the runtime release gate; this preflight never enables a model.')
    except (OSError,ValueError,AttributeError):checks['modelVersion']=False
    warnings.append('Directory/report activation still requires database marker, index and worker checks. No hosting acceptance is implied.')
    return {'scope':'local_configuration_only','passed':all(checks.values()),'checks':checks,'warnings':warnings,'hostingIncluded':False,'secretsPrinted':False}

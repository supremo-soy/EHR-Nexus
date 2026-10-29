"""Generate a DISABLED Windows Task Scheduler plan; never registers or starts a task."""
import argparse,json,subprocess,sys
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree as ET
ROOT=Path(__file__).resolve().parents[2]
FIELDS={'project','keyFile','uploads','destination','envFile','maintenanceTicket'}

def task_plan(config,start,python_path=None):
    if set(config)!=FIELDS or any(not isinstance(config[k],str) or not config[k].strip() for k in FIELDS):raise ValueError('Use only the documented backup configuration fields')
    stamp=datetime.fromisoformat(start)
    if stamp.tzinfo is not None:raise ValueError('Use an explicit local Task Scheduler date and time without an offset')
    for key in FIELDS-{'project'}:
        if not Path(config[key]).is_absolute():raise ValueError('Scheduler paths must be absolute')
    ns='http://schemas.microsoft.com/windows/2004/02/mit/task';ET.register_namespace('',ns)
    def add(parent,name,value=None):
        node=ET.SubElement(parent,'{'+ns+'}'+name)
        if value is not None:node.text=str(value)
        return node
    task=ET.Element('{'+ns+'}Task',{'version':'1.4'})
    info=add(task,'RegistrationInfo');add(info,'Description','EHR Nexus local maintenance backup. Disabled until operator review. Requires a fresh one-use stopped-writer ticket.')
    triggers=add(task,'Triggers');trigger=add(triggers,'CalendarTrigger');add(trigger,'StartBoundary',stamp.isoformat());add(trigger,'Enabled','false')
    daily=add(trigger,'ScheduleByDay');add(daily,'DaysInterval','1')
    principals=add(task,'Principals');principal=add(principals,'Principal');principal.set('id','Operator');add(principal,'LogonType','InteractiveToken');add(principal,'RunLevel','LeastPrivilege')
    settings=add(task,'Settings');add(settings,'MultipleInstancesPolicy','IgnoreNew');add(settings,'DisallowStartIfOnBatteries','true');add(settings,'StopIfGoingOnBatteries','true');add(settings,'StartWhenAvailable','false');add(settings,'Enabled','false');add(settings,'ExecutionTimeLimit','PT2H')
    actions=add(task,'Actions');actions.set('Context','Operator');execute=add(actions,'Exec')
    add(execute,'Command',str(python_path or sys.executable))
    arguments=[str(ROOT/'backend-api/scripts/local_backup_job.py'),'--project',config['project'],'--key-file',config['keyFile'],
               '--uploads',config['uploads'],'--destination',config['destination'],'--env-file',config['envFile'],
               '--maintenance-ticket',config['maintenanceTicket'],'--quiesced']
    add(execute,'Arguments',subprocess.list2cmdline(arguments));add(execute,'WorkingDirectory',str(ROOT/'backend-api'))
    return ET.tostring(task,encoding='utf-16',xml_declaration=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--config',type=Path,required=True);parser.add_argument('--start',required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    try:
        data=task_plan(json.loads(args.config.read_text()),args.start)
        with args.output.open('xb') as file:file.write(data)
        print(json.dumps({'planCreated':True,'taskRegistered':False,'taskEnabled':False,'credentialsStored':False}))
    except Exception as error:print(json.dumps({'planCreated':False,'errorType':type(error).__name__}));raise SystemExit(1)

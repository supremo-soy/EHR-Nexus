import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..');
const python=process.env.EHR_TEST_PYTHON||(process.platform==='win32'?path.join(root,'backend-api/venv/Scripts/python.exe'):'python');
const result=spawnSync(python,['security-tests/quality/inventory.py',...process.argv.slice(2)],{cwd:root,stdio:'inherit'});
if(result.error)console.error(result.error.message);
process.exitCode=result.status??1;

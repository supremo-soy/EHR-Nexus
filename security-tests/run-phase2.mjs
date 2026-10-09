import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const workspace = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const python = process.env.EHR_TEST_PYTHON || (process.platform === 'win32' ? path.join(workspace, 'backend-api', 'venv', 'Scripts', 'python.exe') : 'python');
const result = spawnSync(python, [path.join(workspace, 'backend-api', 'integration-tests', 'phase2_firestore.py'), ...process.argv.slice(2)], {
  cwd: path.join(workspace, 'backend-api'), stdio: 'inherit', env: process.env, timeout: 180000
});
if (result.error) console.error(result.error.message);
process.exit(result.status ?? 1);

import { clearViews, markSignedIn } from '../utils/viewCache';
import { resolveApiBaseUrl } from './apiBaseUrl';

export let target = null;
const projects = ['ehr-nexus-14c3b', 'ehr-nexus-backup'];
const base = resolveApiBaseUrl(import.meta.env.VITE_API_URL, import.meta.env.DEV);

async function readTarget() {
  const response = await fetch(base + '/firebase-target', {
    cache: 'no-store', redirect: 'error', signal: AbortSignal.timeout(10000)
  });
  if (!response.ok) throw new Error('Workspace unavailable');
  const result = await response.json();
  if (!projects.includes(result.config?.projectId) ||
      !/^[a-zA-Z0-9]+$/.test(result.generation || '') ||
      result.config.authDomain !== result.config.projectId + '.firebaseapp.com') {
    throw new Error('Invalid workspace');
  }
  return result;
}

export async function prepareTarget() {
  if (base !== 'https://ehrnexus.duckdns.org/api/v1' && import.meta.env.VITE_FIREBASE_SWITCH !== 'true') return;
  if (!import.meta.env.DEV && !base.startsWith('https://')) throw new Error('HTTPS required');
  target = await readTarget();
  const id = target.config.projectId + ':' + target.generation;
  if (sessionStorage.getItem('ehr-target') !== id) {
    if (target.generation !== 'initialA') {
      clearViews();
      markSignedIn(false);
      sessionStorage.removeItem('ehr-web-session');
    }
    sessionStorage.setItem('ehr-target', id);
  }
  const check = async () => {
    try {
      const current = await readTarget();
      if (current.generation !== target.generation || current.config.projectId !== target.config.projectId) {
        location.replace('/');
      }
    } catch { /* A network outage is not proof of a target change. */ }
  };
  window.addEventListener('pageshow', check);
  window.addEventListener('focus', check);
  window.setInterval(check, 30000);
}

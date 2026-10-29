const storageKey = 'ehr-web-session';
let session = null;
export function beginBrowserSession(uid, fresh = false) {
  let previous;
  try { previous = JSON.parse(sessionStorage.getItem(storageKey) || 'null'); } catch { previous = null; }
  const sessionKey = !fresh && previous?.uid === uid && typeof previous.sessionKey === 'string' ? previous.sessionKey : crypto.randomUUID();
  session = { uid, sessionKey, registered: false };
  try { sessionStorage.setItem(storageKey, JSON.stringify({ uid, sessionKey })); } catch { /* Session remains usable in memory. */ }
  return sessionKey;
}
export function activateBrowserSession(uid, key) { if (session?.uid === uid && session.sessionKey === key) session.registered = true; }
export function browserSessionHeader(uid) { return session?.uid === uid && session.registered ? session.sessionKey : undefined; }
export function browserSessionKey(uid) { return session?.uid === uid ? session.sessionKey : undefined; }
export function resetBrowserSession() { session = null; try { sessionStorage.removeItem(storageKey); } catch { /* No stored session to remove. */ } }

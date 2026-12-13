/**
 * The last data each main screen showed, so a returning user sees it at once (refreshed in the
 * background) instead of an empty loading screen. Clinical data on the device is kept small and short:
 *   - one account at a time: another account's copies are removed when someone signs in;
 *   - "Remember this private device" keeps copies for 24 hours; otherwise only until the browser closes;
 *   - signing out removes every copy.
 * Nothing here is used to make decisions: the server is always asked again.
 */
const PREFIX = 'ehr-view:';
const REMEMBER = 'ehr-view-remember';
const MAX_AGE = 24 * 60 * 60 * 1000;
const MAX_CHARS = 400_000;

function storage() {
  try { return localStorage.getItem(REMEMBER) === '1' ? localStorage : sessionStorage; } catch { return null; }
}

/** Called at sign-in with the "Remember this private device" choice. */
export function rememberViews(remember) {
  try { localStorage.setItem(REMEMBER, remember ? '1' : '0'); } catch { /* storage unavailable: nothing is kept */ }
}

export function readView(key, uid) {
  if (!uid) return null;
  try {
    const raw = storage()?.getItem(PREFIX + uid + ':' + key);
    if (!raw) return null;
    const saved = JSON.parse(raw);
    return saved && Date.now() - saved.at <= MAX_AGE ? saved.data : null;
  } catch { return null; }
}

export function saveView(key, data, uid) {
  if (!uid || data === undefined) return;
  try {
    const raw = JSON.stringify({ at: Date.now(), data });
    if (raw.length <= MAX_CHARS) storage()?.setItem(PREFIX + uid + ':' + key, raw);
  } catch { /* full or unavailable storage: the screen simply loads normally */ }
}

/** Removes saved screens; with keepUid, only those of other accounts. */
export function clearViews(keepUid = null) {
  for (const store of [safe(() => localStorage), safe(() => sessionStorage)]) {
    if (!store) continue;
    try {
      for (const key of Object.keys(store)) {
        if (key.startsWith(PREFIX) && (!keepUid || !key.startsWith(PREFIX + keepUid + ':'))) store.removeItem(key);
      }
    } catch { /* ignore */ }
  }
}

function safe(read) { try { return read(); } catch { return null; } }

const SIGNED_IN = 'ehr-view-signed-in';

/** Remembers that this device had a signed-in user, so the next start shows the page skeleton. */
export function markSignedIn(value) {
  try { if (value) localStorage.setItem(SIGNED_IN, '1'); else localStorage.removeItem(SIGNED_IN); } catch { /* ignore */ }
}

export function wasSignedIn() {
  try { return localStorage.getItem(SIGNED_IN) === '1'; } catch { return false; }
}

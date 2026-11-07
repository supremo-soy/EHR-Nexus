// This browser lock never renews or replaces a server session.
export const SCREEN_TIMEOUTS = [0, 5, 10, 15];
export const screenTimeoutMinutes = value => SCREEN_TIMEOUTS.includes(value) ? value : 15;
export const screenSyncKey = uid => `ehr-screen-sync:${uid}`;
export function publishScreenPreference(uid, minutes, revision) {
  const detail = { type: 'preference', minutes, revision, at: Date.now(), id: crypto.randomUUID() };
  try { localStorage.setItem(`ehr-screen-preference:${uid}`, JSON.stringify(detail)); } catch { /* Current tab still applies the saved preference. */ }
}

// A delayed renewal from before a settings save or reauthentication must not
// restore superseded deadlines in the browser.
export function acceptsSessionPolicy(previous = {}, next = {}) {
  if (Number.isInteger(previous.policyRevision) && (!Number.isInteger(next.policyRevision) || next.policyRevision < previous.policyRevision)) return false;
  if (Number.isFinite(previous.authTime) && (!Number.isFinite(next.authTime) || next.authTime < previous.authTime)) return false;
  return true;
}

export function createScreenTimeout({ uid, minutes, onChange, onActivity, onPreference, onPeerUnlock, target = window, storage }) {
  if (!storage) { try { storage = target.localStorage; } catch { /* Browser storage can be disabled. */ } }
  const key = screenSyncKey(uid), source = crypto.randomUUID();
  let lastActivity = Date.now(), locked = false, reason = 'screen', lease = Infinity, absolute = Infinity;
  let lastPublished = 0, preferenceRevision = -1, appliedPolicy = {};
  minutes = screenTimeoutMinutes(minutes);
  try {
    const saved = JSON.parse(storage?.getItem(key));
    if (saved && Number.isFinite(saved.at) && saved.at <= Date.now()) {
      lastActivity = saved.at;
      locked = saved.type === 'lock' && !(minutes === 0 && saved.reason === 'screen');
      reason = saved.reason === 'screen' ? 'screen' : 'server';
    }
  } catch { /* Use memory when browser storage is unavailable. */ }
  const publish = type => {
    try { storage?.setItem(key, JSON.stringify({ type, reason, at: lastActivity, source, id: crypto.randomUUID() })); } catch { /* In-memory protection remains active. */ }
  };
  const snapshot = () => {
    // Zero disables the optional browser deadline. A server lease or absolute
    // expiration remains authoritative; never fabricate a 15-minute lease.
    const localDeadline = minutes === 0 ? Infinity : lastActivity + minutes * 60000;
    const deadline = Math.min(localDeadline, lease, absolute);
    const cause = deadline === absolute || deadline === lease ? 'server' : 'screen';
    return { locked, reason: locked ? reason : cause, warning: !locked && Date.now() >= deadline - 60000, countdown: Math.max(0, Math.ceil((deadline - Date.now()) / 1000)) };
  };
  const lock = (cause = 'server', broadcast = true) => {
    if (!locked) { locked = true; reason = cause; if (broadcast) publish('lock'); }
    onChange(snapshot());
  };
  const tick = () => {
    const state = snapshot();
    if (!locked && state.countdown <= 0) lock(state.reason);
    else onChange(state);
  };
  const activity = (force = false) => {
    if (!force && Date.now() - lastActivity < 1000) return;
    tick(); // A late event after sleep must not unlock an expired screen.
    if (locked || (!force && snapshot().warning)) return;
    lastActivity = Date.now(); onActivity?.(lastActivity);
    if (force || lastActivity - lastPublished >= 1000) { lastPublished = lastActivity; publish('activity'); }
    tick();
  };
  const unlock = (broadcast = true) => {
    locked = false; lastActivity = Date.now(); onActivity?.(lastActivity);
    if (broadcast) publish('unlock');
    tick();
  };
  const receive = event => {
    if (event.key !== key && event.key !== `ehr-screen-preference:${uid}`) return;
    let row; try { row = JSON.parse(event.newValue); } catch { return; }
    if (!row || row.source === source || !Number.isFinite(row.at) || row.at > Date.now() + 1000) return;
    if (event.key !== key) {
      if (row.type === 'preference' && Number.isInteger(row.revision) && row.revision > preferenceRevision) {
        preferenceRevision = row.revision;
        minutes = screenTimeoutMinutes(row.minutes);
        onPreference?.(minutes); tick();
      }
    } else if (row.type === 'lock') {
      // A tab with an older optional setting must not re-enable this lock.
      if (row.reason !== 'screen' || minutes !== 0) lock(row.reason === 'screen' ? 'screen' : 'server', false);
    }
    else if (row.type === 'unlock') { onPeerUnlock?.(row.at); }
    else if (row.type === 'activity' && row.at > lastActivity && !locked) {
      lastActivity = Math.min(row.at, Date.now()); onActivity?.(lastActivity); tick();
    }
  };
  const input = () => activity();
  const visibility = () => tick();
  const events = ['pointerdown', 'pointermove', 'keydown', 'touchstart', 'wheel'];
  for (const name of events) target.addEventListener(name, input, { passive: true });
  target.addEventListener('storage', receive);
  target.addEventListener('focus', visibility);
  const documentTarget = target.document;
  documentTarget?.addEventListener('visibilitychange', visibility);
  const timer = setInterval(tick, 1000);
  tick();
  return {
    activity, lock, unlock, isLocked: () => locked,
    updateMinutes(value) { minutes = screenTimeoutMinutes(value); tick(); },
    updateLease(value = {}) {
      if (!acceptsSessionPolicy(appliedPolicy, value)) return;
      appliedPolicy = value;
      if (value.timeoutsDisabled === true && value.expiresAt === null && value.absoluteExpiresAt === null) {
        lease = Infinity; absolute = Infinity;
      }
      if (Number.isFinite(value.expiresAt)) lease = value.expiresAt * 1000;
      if (Number.isFinite(value.absoluteExpiresAt)) absolute = value.absoluteExpiresAt * 1000;
      tick();
    },
    destroy() {
      clearInterval(timer);
      for (const name of events) target.removeEventListener(name, input);
      target.removeEventListener('storage', receive); target.removeEventListener('focus', visibility);
      documentTarget?.removeEventListener('visibilitychange', visibility);
    },
  };
}

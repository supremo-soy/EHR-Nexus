/**
 * Pauses background refreshes while nobody is using the page (Firestore read quota).
 *
 * After IDLE_MS without a key, click, touch, scroll or mouse movement, isIdle() is true and timed
 * refreshes skip their turn. The first activity afterwards fires 'ehr-activity-resumed' so pages
 * refresh at once. Until startActivityTracking() runs (main.jsx), nothing is ever idle, so tests
 * and embedded views behave as before.
 */
export const IDLE_MS = 5 * 60 * 1000;
export const RESUMED = 'ehr-activity-resumed';
const EVENTS = ['pointerdown', 'pointermove', 'keydown', 'wheel', 'touchstart', 'scroll'];
let started = false, last = Date.now(), idle = false;

function mark() {
  last = Date.now();
  if (idle) { idle = false; window.dispatchEvent(new Event(RESUMED)); }
}

export function startActivityTracking() {
  if (started || typeof window === 'undefined') return;
  started = true; last = Date.now();
  EVENTS.forEach(name => window.addEventListener(name, mark, { passive: true, capture: true }));
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') mark(); });
}

export function isIdle() {
  if (!started) return false;
  if (!idle && Date.now() - last >= IDLE_MS) idle = true;
  return idle;
}

/** Test helper: forget the tracking state. */
export function resetActivityTracking() { started = false; idle = false; last = Date.now(); }

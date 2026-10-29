import { useSyncExternalStore } from 'react';

const eventName = 'ehr-theme-change';
function savedTheme() {
  try { return localStorage.getItem('theme'); } catch { return null; }
}
export function getThemeMode() {
  const mode = savedTheme();
  return mode === 'dark' || mode === 'light' ? mode : 'system';
}
export function initializeTheme() {
  const preference = savedTheme();
  const dark = preference === 'dark' || (preference !== 'light' && Boolean(window.matchMedia?.('(prefers-color-scheme: dark)').matches));
  document.documentElement.classList.toggle('dark', dark);
}
const snapshot = () => document.documentElement.classList.contains('dark');
function subscribe(notify) {
  const media = window.matchMedia?.('(prefers-color-scheme: dark)');
  const sync = () => { initializeTheme(); notify(); };
  const storage = event => { if (event.key === 'theme' || event.key === null) sync(); };
  window.addEventListener(eventName, notify);
  window.addEventListener('storage', storage);
  media?.addEventListener?.('change', sync);
  return () => { window.removeEventListener(eventName, notify); window.removeEventListener('storage', storage); media?.removeEventListener?.('change', sync); };
}
function setTheme(mode) {
  if (mode === 'system') {
    try { localStorage.removeItem('theme'); } catch { /* Apply the system theme without storage. */ }
    document.documentElement.classList.toggle('dark', Boolean(window.matchMedia?.('(prefers-color-scheme: dark)').matches));
    window.dispatchEvent(new Event(eventName));
    return;
  }
  if (!['light', 'dark'].includes(mode)) return;
  const dark = mode === 'dark';
  document.documentElement.classList.toggle('dark', dark);
  try { localStorage.setItem('theme', dark ? 'dark' : 'light'); } catch { /* Theme still works when storage is unavailable. */ }
  window.dispatchEvent(new Event(eventName));
}
function toggleTheme() { setTheme(snapshot() ? 'light' : 'dark'); }
export function useTheme() {
  const isDarkMode = useSyncExternalStore(subscribe, snapshot, () => false);
  return { isDarkMode, toggleDarkMode: toggleTheme, setTheme };
}

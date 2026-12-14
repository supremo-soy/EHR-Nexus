import { screenTimeoutMinutes } from '../services/screenTimeout';
export const defaultPreferences = { screenTimeoutMinutes: 15, theme: 'system', textSize: 'normal', density: 'comfortable', documents: true, appointments: true, system: true, reminders: true };
export function normalizePreferences(value = {}) {
  return { screenTimeoutMinutes: screenTimeoutMinutes(value.screenTimeoutMinutes), theme: ['light', 'dark', 'system'].includes(value.theme) ? value.theme : 'system', textSize: ['normal', 'large', 'larger'].includes(value.textSize) ? value.textSize : 'normal', density: value.density === 'compact' ? 'compact' : 'comfortable', ...Object.fromEntries(['documents', 'appointments', 'system', 'reminders'].map(key => [key, typeof value[key] === 'boolean' ? value[key] : true])) };
}
export function applyReadingPreferences(value = {}) {
  const preferences = normalizePreferences(value);
  document.documentElement.dataset.textSize = preferences.textSize;
  document.documentElement.dataset.density = preferences.density;
}
export function notificationVisible(item, value = {}) {
  const preferences = normalizePreferences(value);
  if (item.priority === 'critical' || item.requiresAction === true) return true;
  if (String(item.kind || '').includes('reminder') && !preferences.reminders) return false;
  // Doctor's orders and prescriptions follow the documents setting (clinical paperwork for the patient).
  if (item.kind === 'record-request' || item.kind === 'uploaded-document' || item.kind === 'doctor-order' || ['documents', 'orders'].includes(item.category)) return preferences.documents;
  if (String(item.kind || '').startsWith('appointment') || item.category === 'appointments') return preferences.appointments;
  return preferences.system;
}

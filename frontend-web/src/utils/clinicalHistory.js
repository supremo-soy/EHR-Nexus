import { clinicDateKey } from './clinicalFormatters';
const number = value => value === null || value === undefined || value === '' || !Number.isFinite(Number(value)) ? null : Number(value);
// Plot signed structured measurements only. Free-text SOAP fragments have no
// reliable measurement/unit provenance and remain available in the clinical note.
export function consultationVitalHistory(rows = []) {
  return rows.flatMap(row => {
    if (row.status !== 'Finalized') return [];
    const vitals = row.clinicalSnapshot?.vitals;
    const stamp = row.encounterDate || row.finalizedAt || row.date;
    if (!vitals || !stamp || Number.isNaN(new Date(stamp).getTime())) return [];
    const bp = typeof vitals.bp === 'string' && /^\d{2,3}\/\d{2,3}$/.test(vitals.bp) ? vitals.bp.split('/').map(Number) : [null, null];
    const raw = number(vitals.temp);
    const temp = raw === null ? null : vitals.temperatureUnit === 'C' ? raw : vitals.temperatureUnit === 'F' ? (raw - 32) * 5 / 9 : null;
    const point = { consultationId: row.id, date: clinicDateKey(stamp), systolic: bp[0], diastolic: bp[1], hr: number(vitals.hr), temp };
    return [point.systolic, point.hr, point.temp].some(value => value !== null) ? [point] : [];
  }).sort((a, b) => a.date.localeCompare(b.date));
}

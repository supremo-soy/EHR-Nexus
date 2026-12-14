// '2026-12-14T13:07' (clinic time, stamped by the server at intake) as 'Dec 14, 2026, 1:07 PM'.
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

export function displayMeasuredAt(value) {
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(String(value || ''));
  if (!match) return String(value || '');
  const [, year, month, day, hour, minute] = match;
  const h = Number(hour);
  return `${MONTHS[Number(month) - 1]} ${Number(day)}, ${year}, ${h % 12 || 12}:${minute} ${h < 12 ? 'AM' : 'PM'}`;
}

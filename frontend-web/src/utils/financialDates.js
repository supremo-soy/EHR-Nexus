export function financialTimestamp(value) {
  if (typeof value !== 'string') return null;
  const text = value.trim();
  const match = text.match(/^(\d{4}-\d{2}-\d{2})(?:T(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})?)?$/);
  if (!match) return null;
  const day = new Date(`${match[1]}T00:00:00Z`);
  if (!Number.isFinite(day.getTime()) || day.toISOString().slice(0, 10) !== match[1]) return null;
  const normalized = !text.includes('T') ? `${text}T00:00:00Z` : /(?:Z|[+-]\d{2}:\d{2})$/.test(text) ? text : `${text}Z`;
  const stamp = Date.parse(normalized);
  return Number.isFinite(stamp) ? stamp : null;
}

export function paymentTimestamp(row) {
  for (const field of ['transactionAt', 'paidAt', 'createdAt', 'verifiedAt']) {
    const stamp = financialTimestamp(row[field]);
    if (stamp !== null) return stamp;
  }
  return null;
}

export function sortFinancialHistory(rows, kind) {
  const stamp = row => kind === 'payment' ? paymentTimestamp(row) : financialTimestamp(row.createdAt);
  return [...rows].sort((left, right) => {
    const a = stamp(left), b = stamp(right);
    if (a === null && b !== null) return 1;
    if (a !== null && b === null) return -1;
    return (a !== null && b !== null ? b - a : 0) || String(left.reference || left.id || '').localeCompare(String(right.reference || right.id || ''));
  });
}

export function displayFinancialDate(value) {
  const stamp = financialTimestamp(value);
  return stamp === null ? 'Date not recorded' : new Intl.DateTimeFormat('en-PH', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Manila' }).format(new Date(stamp));
}

// What a doctor still needs before signing prescriptions and certificates (the server enforces the same rule).
const text = value => typeof value === 'string' ? value.trim() : '';

export function signingReadiness(details) {
  const missing = [];
  if (!text(details?.prcNumber) && !text(details?.license)) missing.push('PRC number');
  if (!text(details?.ptrNumber)) missing.push('PTR number');
  if (!text(details?.signatureUrl)) missing.push('saved signature');
  return missing;
}

// Short-lived, tab-only recovery for sensitive invitation and setup proofs.
// Never store passwords or signed-in session tokens here.
const lifetime = 10 * 60 * 1000;
const keyFor = kind => `ehr-invitation-proof:${kind}`;
const valid = value => /^[a-f0-9]{64}$/.test(value?.invitationId || '') && /^[A-Za-z0-9_-]{43}$/.test(value?.token || '');
export function clearActivationProof(kind) {
  try { sessionStorage.removeItem(keyFor(kind)); } catch { /* Storage can be unavailable. */ }
}
export function readActivationProof(kind) {
  const params = new URLSearchParams(window.location.hash.slice(1));
  if (window.location.hash) {
    const proof = {invitationId:params.get('invitation') || '',token:params.get('token') || '',expiresAt:Date.now()+lifetime};
    if (kind === 'doctor' && params.get('solo') === '1') proof.soloPractice = true;
    if (kind === 'patient' && params.get('clinicLink') === 'true') proof.clinicLink = true;
    if (['doctor','secretary','patient','clinic'].includes(kind) && !proof.clinicLink && params.get('oobCode') && params.get('oobCode').length <= 2048) proof.passwordSetupCode = params.get('oobCode');
    clearActivationProof(kind);
    if (!valid(proof)) return {};
    try { sessionStorage.setItem(keyFor(kind),JSON.stringify(proof)); } catch { /* The email link still works for this page load. */ }
    return proof;
  }
  try {
    const proof = JSON.parse(sessionStorage.getItem(keyFor(kind)) || 'null');
    if (valid(proof) && Number.isFinite(proof.expiresAt) && proof.expiresAt > Date.now() && proof.expiresAt <= Date.now()+lifetime) return proof;
  } catch { /* Ignore unavailable or malformed storage. */ }
  clearActivationProof(kind);
  return {};
}
export function markPasswordConfigured(kind) {
  try {
    const proof = JSON.parse(sessionStorage.getItem(keyFor(kind)) || 'null');
    if (valid(proof)) { delete proof.passwordSetupCode; proof.passwordConfigured = true; sessionStorage.setItem(keyFor(kind), JSON.stringify(proof)); }
  } catch { /* Continue in this tab even if storage is unavailable. */ }
}

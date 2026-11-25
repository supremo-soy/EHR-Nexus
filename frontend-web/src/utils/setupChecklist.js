// What each account's setup asks for. The invitation email lists the same items (services/invitation_mail.py).
export function setupChecklist(accountKind, { solo = false, clinicLink = false } = {}) {
  if (accountKind === 'doctor') {
    return ['Your specialty', 'Your PRC number', 'Your PTR number', 'Your mobile number',
      'A way to sign on screen (finger or mouse); your signature is needed to sign prescriptions',
      ...(solo ? ['Your practice name and address', 'Your practice phone number or email address'] : [])];
  }
  if (accountKind === 'secretary' || accountKind === 'clinic') return ['Your mobile number'];
  if (clinicLink) return ['The password you already use for EHR Nexus'];
  return ['Your date of birth, as recorded by the clinic'];
}

/** What an existing doctor or secretary account still needs, with the Settings section that collects it. */
export function missingSetup(role, profile) {
  const has = value => typeof value === 'string' && value.trim() !== '';
  const missing = [];
  if (role === 'Doctor') {
    if (!has(profile?.prcNumber) && !has(profile?.license)) missing.push(['PRC number', 'professional']);
    if (!has(profile?.ptrNumber)) missing.push(['PTR number', 'professional']);
    if (!has(profile?.signatureUrl)) missing.push(['signature', 'professional']);
  }
  // Older accounts keep the number under contactNumber or mobileNumber (Settings reads all three).
  const phone = [profile?.phone, profile?.contactNumber, profile?.mobileNumber].some(has);
  if ((role === 'Doctor' || role === 'Secretary') && !phone) missing.push(['mobile number', 'profile']);
  return missing;
}

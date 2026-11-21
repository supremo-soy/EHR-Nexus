// Password rules shown before a new password is chosen (activation and Settings > Change password).
// Firebase Authentication still applies its own account policy on top of these.
export const PASSWORD_RULES = [
  ['length', 'At least 8 characters', password => password.length >= 8],
  ['letter', 'At least one letter', password => /\p{L}/u.test(password)],
  ['number', 'At least one number', password => /\d/.test(password)],
  ['email', 'Not the same as your email', (password, email) => !email || password.trim().toLowerCase() !== String(email).trim().toLowerCase()],
];

export function passwordChecks(password = '', email = '') {
  return PASSWORD_RULES.map(([key, label, test]) => ({ key, label, ok: Boolean(password) && test(password, email) }));
}

/** The first unmet rule as a sentence, or '' when the password meets every rule. */
export function passwordProblem(password = '', email = '') {
  const unmet = passwordChecks(password, email).find(check => !check.ok);
  return unmet ? `Choose a password with: ${unmet.label.toLowerCase()}.` : '';
}

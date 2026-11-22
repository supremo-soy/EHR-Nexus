import { appointmentDate, clinicToday } from './appointmentPresentation';

export const emptyRegistration = () => ({ firstName: '', middleName: '', lastName: '', suffix: '', dob: '', dobUnknown: false, estimatedAge: '', gender: '', civilStatus: 'unknown', occupation: '', phone: '', noPhone: false, email: '', city: '', address: '', guardian: '', guardianPhone: '', emergencyName: '', emergencyPhone: '', relationship: '', provider: '', policy: '', privacyConsent: false });
export const CIVIL_STATUSES = [['unknown', 'Not recorded'], ['single', 'Single'], ['married', 'Married'], ['widowed', 'Widowed'], ['separated', 'Separated'], ['divorced', 'Divorced']];
/** A stored civil status as a list value; older records saved 'Single', 'Married' and so on. */
export const civilStatusOf = value => { const key = String(value || '').trim().toLowerCase(); return CIVIL_STATUSES.some(([option]) => option === key) ? key : 'unknown'; };
export const SEX_CHOICES = [['', 'Select sex'], ['male', 'Male'], ['female', 'Female'], ['other', 'Other'], ['unknown', 'Not disclosed']];
export const cleanRegistrationText = value => String(value || '').trim().replace(/\s+/g, ' ');
const FLAGS = new Set(['privacyConsent', 'noPhone', 'dobUnknown']);
const cleaned = form => Object.fromEntries(Object.entries(form).filter(([key]) => !FLAGS.has(key)).map(([key, value]) => [key, cleanRegistrationText(value)]));
const wholeYears = value => /^\d{1,3}$/.test(value) && Number(value) <= 130 ? Number(value) : null;
/** Age in years from the birth date, or the estimated age when the birth date is unknown; null if neither is usable. */
export function registrationAge(form, today = clinicToday()) {
  const data = cleaned(form);
  if (form.dobUnknown) return wholeYears(data.estimatedAge);
  if (!data.dob || !appointmentDate(data.dob) || data.dob > today) return null;
  return Number(today.slice(0, 4)) - Number(data.dob.slice(0, 4)) - (today.slice(5) < data.dob.slice(5) ? 1 : 0);
}
export function validRegistrationPhone(value) {
  if (!value) return true;
  const match = value.match(/^(\+?[\d\s().-]+?)(?:\s*(?:ext\.?|x|#)\s*(\d{1,6}))?$/i);
  const digits = match?.[1].replace(/\D/g, '').length || 0;
  return Boolean(match && digits >= 7 && digits <= 15);
}
export function registrationErrors(form, today = clinicToday()) {
  const data = cleaned(form), errors = {};
  for (const [key, label] of [['firstName', 'First name'], ['middleName', 'Middle name'], ['lastName', 'Last name'], ['suffix', 'Suffix']]) {
    if (['firstName', 'lastName'].includes(key) && !data[key]) errors[key] = `${label} is required.`;
    else if (data[key] && (!/[\p{L}\p{M}]/u.test(data[key]) || /[<>]/.test(data[key]) || [...data[key]].some(character => character.codePointAt(0) < 32))) errors[key] = `Enter a valid ${label.toLowerCase()}.`;
    else if (data[key].length > (key === 'suffix' ? 25 : 100)) errors[key] = `${label} is too long.`;
  }
  if (form.dobUnknown) {
    if (wholeYears(data.estimatedAge) === null) errors.estimatedAge = 'Enter the estimated age in whole years (0–130).';
  } else if (!data.dob) errors.dob = 'Enter the date of birth, or tick “Birth date unknown” and give an estimated age.';
  else {
    if (!appointmentDate(data.dob)) errors.dob = 'Choose a valid date of birth.';
    else if (data.dob > today) errors.dob = 'Date of birth cannot be in the future.';
    else {
      const age = Number(today.slice(0, 4)) - Number(data.dob.slice(0, 4)) - (today.slice(5) < data.dob.slice(5) ? 1 : 0);
      if (age > 130) errors.dob = 'Check the birth year. The supported age range is 0–130 years.';
    }
  }
  if (!['male', 'female', 'other', 'unknown'].includes(data.gender)) errors.gender = 'Choose the patient’s sex, or Not disclosed.';
  if (data.civilStatus && !CIVIL_STATUSES.some(([value]) => value === data.civilStatus)) errors.civilStatus = 'Choose a listed civil status or Not recorded.';
  for (const field of ['phone', 'emergencyPhone', 'guardianPhone']) {
    if (data[field] && (!validRegistrationPhone(data[field]) || data[field].length > 40)) errors[field] = 'Enter 7–15 digits. Country codes and short extensions are supported.';
  }
  if (data.email && (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(data.email) || data.email.length > 254)) errors.email = 'Enter a valid email address, or leave it blank.';
  if (!form.noPhone && !data.phone) errors.phone = 'Enter a phone number, or tick “No phone” and add an emergency contact.';
  if (!data.city) errors.city = 'Enter the city or municipality.';
  const age = registrationAge(form, today);
  if (age !== null && age < 18 && !data.guardian) errors.guardian = 'A parent or guardian is required for patients under 18.';
  if (form.noPhone || [data.emergencyName, data.emergencyPhone, data.relationship].some(Boolean)) {
    if (!data.emergencyName) errors.emergencyName = 'Add the emergency contact’s name.';
    if (!data.emergencyPhone) errors.emergencyPhone = 'Add the emergency contact’s phone number.';
  }
  for (const [key, max] of [['address', 400], ['city', 100], ['guardian', 150], ['emergencyName', 150], ['relationship', 60], ['provider', 100], ['policy', 100], ['occupation', 100]]) {
    if ((data[key] || '').length > max) errors[key] = `Use ${max} characters or fewer.`;
  }
  if (form.privacyConsent !== true) errors.privacyConsent = 'Confirm that the patient was informed of the privacy notice and consents.';
  return errors;
}
export function registrationPayload(form, id) {
  const data = cleaned(form);
  return { id, f_name: data.firstName, m_name: data.middleName, l_name: data.lastName, suffixName: data.suffix,
    dob: form.dobUnknown ? null : data.dob || null, ...(form.dobUnknown && wholeYears(data.estimatedAge) !== null ? { age: wholeYears(data.estimatedAge) } : {}), gender: data.gender || 'unknown', civilStatus: data.civilStatus || 'unknown', occupation: data.occupation || '', contactNumber: form.noPhone ? '' : data.phone, email: data.email,
    address: [data.address, data.city].filter(Boolean).join(', '), guardianName: data.guardian, ...(data.guardianPhone ? { guardianPhone: data.guardianPhone } : {}), insuranceProvider: data.provider, policyNumber: data.policy, status: 'Active',
    ...(form.privacyConsent === true ? { privacyConsent: true } : {}),
    ...(data.emergencyName || data.emergencyPhone || data.relationship ? { emergencyContact: { name: data.emergencyName, phone: data.emergencyPhone, relationship: data.relationship } } : {}) };
}
export function registrationName(data) {
  return [data.f_name, data.m_name, data.l_name, data.suffixName].filter(Boolean).join(' ');
}
export function confirmedRegistration(patient, payload) {
  if (!patient || patient.id !== payload.id || cleanRegistrationText(patient.name) !== registrationName(payload) || (patient.dob || null) !== payload.dob) {
    throw new Error('Registration could not be confirmed. Check its status before trying again.');
  }
  return patient;
}

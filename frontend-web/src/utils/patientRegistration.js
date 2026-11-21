import { appointmentDate, clinicToday } from './appointmentPresentation';

export const emptyRegistration = () => ({ firstName: '', middleName: '', lastName: '', suffix: '', dob: '', gender: 'unknown', civilStatus: 'unknown', occupation: '', phone: '', email: '', address: '', guardian: '', emergencyName: '', emergencyPhone: '', relationship: '', provider: '', policy: '', privacyConsent: false });
export const CIVIL_STATUSES = [['unknown', 'Not recorded'], ['single', 'Single'], ['married', 'Married'], ['widowed', 'Widowed'], ['separated', 'Separated']];
export const cleanRegistrationText = value => String(value || '').trim().replace(/\s+/g, ' ');
export function validRegistrationPhone(value) {
  if (!value) return true;
  const match = value.match(/^(\+?[\d\s().-]+?)(?:\s*(?:ext\.?|x|#)\s*(\d{1,6}))?$/i);
  const digits = match?.[1].replace(/\D/g, '').length || 0;
  return Boolean(match && digits >= 7 && digits <= 15);
}
export function registrationErrors(form, today = clinicToday()) {
  const data = Object.fromEntries(Object.entries(form).filter(([key]) => key !== 'privacyConsent').map(([key, value]) => [key, cleanRegistrationText(value)])), errors = {};
  for (const [key, label] of [['firstName', 'First name'], ['middleName', 'Middle name'], ['lastName', 'Last name'], ['suffix', 'Suffix']]) {
    if (['firstName', 'lastName'].includes(key) && !data[key]) errors[key] = `${label} is required.`;
    else if (data[key] && (!/[\p{L}\p{M}]/u.test(data[key]) || /[<>]/.test(data[key]) || [...data[key]].some(character => character.codePointAt(0) < 32))) errors[key] = `Enter a valid ${label.toLowerCase()}.`;
    else if (data[key].length > (key === 'suffix' ? 25 : 100)) errors[key] = `${label} is too long.`;
  }
  if (data.dob) {
    if (!appointmentDate(data.dob)) errors.dob = 'Choose a valid date of birth.';
    else if (data.dob > today) errors.dob = 'Date of birth cannot be in the future.';
    else {
      const age = Number(today.slice(0, 4)) - Number(data.dob.slice(0, 4)) - (today.slice(5) < data.dob.slice(5) ? 1 : 0);
      if (age > 130) errors.dob = 'Check the birth year. The supported age range is 0–130 years.';
    }
  }
  if (!['male', 'female', 'other', 'unknown'].includes(data.gender)) errors.gender = 'Choose a listed gender or Not recorded.';
  if (data.civilStatus && !CIVIL_STATUSES.some(([value]) => value === data.civilStatus)) errors.civilStatus = 'Choose a listed civil status or Not recorded.';
  for (const field of ['phone', 'emergencyPhone']) {
    if (data[field] && (!validRegistrationPhone(data[field]) || data[field].length > 40)) errors[field] = 'Enter 7–15 digits. Country codes and short extensions are supported.';
  }
  if (data.email && (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(data.email) || data.email.length > 254)) errors.email = 'Enter a valid email address, or leave it blank.';
  if ([data.emergencyName, data.emergencyPhone, data.relationship].some(Boolean)) {
    if (!data.emergencyName) errors.emergencyName = 'Add the emergency contact’s name.';
    if (!data.emergencyPhone) errors.emergencyPhone = 'Add the emergency contact’s phone number.';
  }
  for (const [key, max] of [['address', 500], ['guardian', 150], ['emergencyName', 150], ['relationship', 60], ['provider', 100], ['policy', 100], ['occupation', 100]]) {
    if ((data[key] || '').length > max) errors[key] = `Use ${max} characters or fewer.`;
  }
  if (form.privacyConsent !== true) errors.privacyConsent = 'Confirm that the patient was informed of the privacy notice and consents.';
  return errors;
}
export function registrationPayload(form, id) {
  const data = Object.fromEntries(Object.entries(form).filter(([key]) => key !== 'privacyConsent').map(([key, value]) => [key, cleanRegistrationText(value)]));
  return { id, f_name: data.firstName, m_name: data.middleName, l_name: data.lastName, suffixName: data.suffix,
    dob: data.dob || null, gender: data.gender || 'unknown', civilStatus: data.civilStatus || 'unknown', occupation: data.occupation || '', contactNumber: data.phone, email: data.email,
    address: data.address, guardianName: data.guardian, insuranceProvider: data.provider, policyNumber: data.policy, status: 'Active',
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

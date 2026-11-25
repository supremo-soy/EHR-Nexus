import { validRegistrationPhone } from './patientRegistration';

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const PERMIT = /^[A-Za-z0-9][A-Za-z0-9 ./#-]{2,59}$/;
const filled = value => String(value || '').trim();

/** The first thing to correct on the clinic registration form, or ''. The server applies the same rules. */
export function registrationProblem(form) {
  if (!filled(form.clinicName)) return 'Enter the clinic name.';
  if (!filled(form.address)) return 'Enter the clinic address.';
  if (!filled(form.phone) && !filled(form.email)) return 'Enter the clinic phone or the clinic email.';
  if (filled(form.email) && !EMAIL.test(filled(form.email))) return 'Enter a valid clinic email address.';
  const permits = [filled(form.businessPermitNumber), filled(form.dohLicenseNumber)].filter(Boolean);
  if (!permits.length) return 'Enter the business permit number or the DOH license number.';
  if (permits.some(value => !PERMIT.test(value))) return 'Enter the permit number as printed on the permit.';
  if (!filled(form.f_name) || !filled(form.l_name)) return 'Enter the first and last name of the clinic administrator.';
  if (!filled(form.adminPhone) || !validRegistrationPhone(filled(form.adminPhone))) return 'Enter the mobile number of the clinic administrator (7–15 digits).';
  if (!EMAIL.test(filled(form.adminEmail))) return 'Enter a valid email address for the clinic administrator.';
  if (form.confirmed !== true) return 'Confirm that the details are true and that you may register this clinic.';
  return '';
}

export const clinicAdminStates = {
  active: ['Active', 'done'], invited: ['Setup pending', 'waiting'], inactive: ['Deactivated', 'problem'], none: ['No administrator', 'neutral'],
};
export const registrationStates = { 'pending-review': ['Waiting for review', 'waiting'], approved: ['Approved', 'done'], rejected: ['Refused', 'problem'] };
export const invitationStates = {
  preparing: ['Preparing', 'waiting'], pending: ['Waiting for setup', 'waiting'], 'awaiting-approval': ['Ready to approve', 'review'], active: ['Active', 'done'],
  expired: ['Expired', 'problem'], revoked: ['Cancelled', 'neutral'], blocked: ['Email already in use', 'problem'], 'needs-review': ['Needs review', 'problem'],
};
export const deliveryStates = { 'not-sent': 'Email not sent', sending: 'Email sending', sent: 'Email sent', unconfirmed: 'Email delivery unconfirmed', 'existing-account': 'An account already uses this email' };
export const positions = [['secretary', 'Secretary'], ['receptionist', 'Receptionist'], ['nurse', 'Nurse'], ['medical-assistant', 'Medical assistant'], ['other', 'Other']];

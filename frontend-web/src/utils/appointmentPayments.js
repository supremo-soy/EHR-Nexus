export const consultationMoney = (amount, currency = 'PHP') => new Intl.NumberFormat('en-PH', { style: 'currency', currency }).format(amount / 100);
export const doctorClinics = doctor => doctor.affiliations?.length
  ? doctor.affiliations.map(row => row?.name).filter(name => typeof name === 'string' && name.trim())
  : [doctor.clinic || 'General Clinic'];

// Reject incomplete/stale setup responses rather than inventing a price or policy.
export function validPaymentPreview(value, doctorId, clinicName) {
  return value?.mode === 'sandbox' && value.demo === true && value.estimateOnly === true
    && typeof value.checkoutAvailable === 'boolean' && value.doctorId === doctorId && value.clinicName === clinicName
    && value.currency === 'PHP' && typeof value.policyVersion === 'string' && Boolean(value.policyVersion)
    && ['at_booking', 'after_clinic_approval'].includes(value.paymentDue) && value.service?.id === 'consultation'
    && value.service.appointmentType === 'Consultation' && Number.isSafeInteger(value.service.amountMinor)
    && value.service.amountMinor >= 2000 && value.service.amountMinor <= 10000000
    && Array.isArray(value.methods) && value.methods.map(method => method.id).join(',') === 'gcash,paymaya,card'
    && ['paymentDeadlineHours', 'cancellationNoticeDays', 'refundPercent', 'noShowRefundPercent'].every(key => Number.isInteger(value[key]) && value[key] >= 0)
    && value.refundPercent <= 100 && value.noShowRefundPercent <= 100;
}

export function validAppointmentQuote(value, doctorId, clinicName) {
  return validPaymentPreview({ ...value, estimateOnly: true }, doctorId, clinicName)
    && value.estimateOnly === false && typeof value.id === 'string' && Boolean(value.id)
    && value.amountMinor === value.service.amountMinor && Number.isFinite(Date.parse(value.expiresAt))
    && Date.parse(value.expiresAt) > Date.now();
}

export function safeCheckoutUrl(value) {
  try { const url = new URL(value); return url.protocol === 'https:' && url.hostname === 'checkout.paymongo.com' && !url.username && !url.password && (!url.port || url.port === '443'); }
  catch { return false; }
}

import { readFileSync } from 'node:fs';
import { expect, test } from 'vitest';
import { validPaymentPreview, validAppointmentQuote, safeCheckoutUrl } from '../frontend-web/src/utils/appointmentPayments.js';
const fixture=JSON.parse(readFileSync('fixtures/android-patient-booking-contract.json','utf8'));
test('native fee fixture matches web policy validation including disabled collection and server clinic day',()=>{
  expect(validPaymentPreview(fixture.preview,'doctor-a','General Clinic')).toBe(true);
  expect(fixture.preview.checkoutAvailable).toBe(false);
  expect(validPaymentPreview({...fixture.preview,mode:'live'},'doctor-a','General Clinic')).toBe(false);
  expect(validPaymentPreview(fixture.preview,'another-doctor','General Clinic')).toBe(false);
});
test('native accepted quote retains server fee and policy and cannot be accepted after expiry',()=>{
  const quote={...fixture.preview,estimateOnly:false,id:fixture.command.quoteId,amountMinor:50000,expiresAt:'2099-01-01T00:00:00Z'};
  expect(validAppointmentQuote(quote,'doctor-a','General Clinic')).toBe(true);
  expect(validAppointmentQuote({...quote,amountMinor:1},'doctor-a','General Clinic')).toBe(false);
  expect(validAppointmentQuote({...quote,expiresAt:'2000-01-01T00:00:00Z'},'doctor-a','General Clinic')).toBe(false);
  expect(fixture.command.status).toBe('pending');expect(fixture.command).not.toHaveProperty('paymentStatus');
});
test('hosted checkout fixture uses the same provider allowlist while processing remains unverified',()=>{
  expect(safeCheckoutUrl(fixture.checkoutUrl)).toBe(true);
  for(const value of ['http://checkout.paymongo.com/a','https://checkout.paymongo.com.evil.test/a','https://user:password@checkout.paymongo.com/a','intent://checkout.paymongo.com/a'])expect(safeCheckoutUrl(value)).toBe(false);
  expect(fixture.payment.paymentStatus).toBe('processing');expect(fixture.payment.paymentReferences).toEqual([]);
});

import { beforeEach, afterEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
const mocks = vi.hoisted(() => ({ status: vi.fn(), checkout: vi.fn(), close: vi.fn(), updated: vi.fn(), receipt: vi.fn() }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: { getAppointmentPayment: mocks.status, createAppointmentCheckout: mocks.checkout, downloadPaymentReceipt: mocks.receipt } }));
import AppointmentCheckoutModal from '../frontend-web/src/components/appointments/AppointmentCheckoutModal';
import { validAppointmentQuote, safeCheckoutUrl } from '../frontend-web/src/utils/appointmentPayments';
let host, root;
const status = extra => ({ appointmentId: 'synthetic-booking', mode: 'sandbox', status: 'awaiting_payment', paymentStatus: 'unpaid',
  checkoutAvailable: false, quoteId: 'synthetic-quote', feeQuote: { amountMinor: 50000, currency: 'PHP' },
  paymentDueAt: '2099-11-03T01:00:00Z', ...extra });
const button = text => [...document.querySelectorAll('button')].find(node => node.textContent.trim() === text);
const render = () => act(async () => root.render(React.createElement(AppointmentCheckoutModal, { appointmentId: 'synthetic-booking', onClose: mocks.close, onUpdated: mocks.updated })));
const click = text => act(async () => button(text).click());
beforeEach(() => {
  globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true; vi.clearAllMocks();
  mocks.status.mockResolvedValue(status());
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); host.remove(); });

test('missing configuration keeps payment disabled and wallets prominent', async () => {
  await render(); expect(document.body.textContent).not.toContain('Test mode');
  expect(document.body.textContent).toContain('500.00'); expect(document.body.textContent).toContain('GCash');
  expect(button('Continue to payment').disabled).toBe(true); expect(mocks.checkout).not.toHaveBeenCalled();
});
test('returning from checkout never changes server unpaid into paid', async () => {
  history.replaceState({}, '', '/patient/appointments?checkout=returned'); await render();
  expect(document.body.textContent).toContain('we wait for verified provider notification');
  expect(document.body.textContent).not.toContain('Your appointment is confirmed'); expect(mocks.updated).not.toHaveBeenCalled();
});
test('only server verified paid state shows confirmation', async () => {
  mocks.status.mockResolvedValue(status({ status: 'confirmed', paymentStatus: 'paid' })); await render();
  expect(document.body.textContent).toContain('Payment verified. Your appointment is confirmed.');
  expect(button('Continue to payment')).toBeUndefined(); expect(mocks.updated).toHaveBeenCalled();
});

test('payment summary shows the actual outstanding amount and keeps actions in the footer', async () => {
  mocks.status.mockResolvedValue(status({checkoutAvailable:true,amountDueMinor:25000,remainingCreditMinor:25000}));
  await render();
  const summary = document.querySelector('[aria-label="Consultation fee"]');
  expect(summary.textContent).toContain('250.00');
  expect(summary.textContent).not.toContain('500.00');
  expect(document.querySelector('footer').contains(button('Continue to payment'))).toBe(true);
  expect(document.querySelectorAll('[aria-label="Available payment methods"] button')).toHaveLength(0);
});

test('verified receipt includes readable verification date and expandable provider reference', async () => {
  mocks.status.mockResolvedValue(status({status:'confirmed',paymentStatus:'paid',paymentReferences:[{reference:'pay_synthetic_receipt',amountMinor:50000,verifiedAt:'2026-10-16T05:00:00Z'}]}));
  await render();
  expect(document.body.textContent).toContain('Payment verified');
  expect(document.body.textContent).toContain('Oct 16, 2026');
  expect(document.body.textContent).toContain('pay_synthetic_receipt');
  expect(document.body.textContent).not.toContain('Choose at checkout');
});
test('late paid reservation asks for clinic review without claiming confirmed', async () => {
  mocks.status.mockResolvedValue(status({ status: 'payment_review', paymentStatus: 'paid' })); await render();
  expect(document.body.textContent).toContain('reservation needs clinic review');
  expect(document.body.textContent).not.toContain('Your appointment is confirmed');
});
test('expired and under-review bookings cannot start checkout', async () => {
  mocks.status.mockResolvedValue(status({ status: 'pending' })); await render();
  expect(document.body.textContent).toContain('clinic must approve'); expect(button('Continue to payment')).toBeUndefined();
  mocks.status.mockResolvedValue(status({ paymentDueAt: '2000-01-01T00:00:00Z', checkoutAvailable: true }));
  await click('Refresh status'); expect(button('Continue to payment').disabled).toBe(true);
});
test('invalid provider destination is blocked and command sends no amount', async () => {
  mocks.status.mockResolvedValue(status({ checkoutAvailable: true }));
  mocks.checkout.mockResolvedValue({ appointmentId: 'synthetic-booking', mode: 'sandbox', checkoutUrl: 'https://evil.example/pay' });
  await render(); await click('Continue to payment');
  expect(document.body.textContent).toContain('address could not be verified');
  expect(mocks.checkout).toHaveBeenCalledWith({ appointmentId: 'synthetic-booking', quoteId: 'synthetic-quote', idempotencyKey: expect.any(String) });
});
test('simultaneous clicks and dismissal cannot interrupt checkout creation', async () => {
  let reject; mocks.status.mockResolvedValue(status({ checkoutAvailable: true })); mocks.checkout.mockImplementation(() => new Promise((resolve, fail) => { reject = fail; }));
  await render(); await act(async () => { button('Continue to payment').click(); button('Continue to payment').click(); document.querySelector('[aria-label="Close dialog"]').click(); });
  expect(mocks.checkout).toHaveBeenCalledOnce(); expect(mocks.close).not.toHaveBeenCalled();
  await act(async () => reject(new Error('Synthetic provider timeout')));
});
test('stale responses after closing cannot report confirmation', async () => {
  let resolve; mocks.status.mockImplementation(() => new Promise(done => { resolve = done; })); await render();
  await act(async () => root.render(null)); await act(async () => resolve(status({ status: 'confirmed', paymentStatus: 'paid' })));
  expect(mocks.updated).not.toHaveBeenCalled();
});
test('safe checkout URL requires HTTPS and exact provider host', () => {
  expect(safeCheckoutUrl('https://checkout.paymongo.com/synthetic')).toBe(true);
  for (const url of ['http://checkout.paymongo.com/x', 'https://checkout.paymongo.com.evil.test/x', 'https://checkout.paymongo.com@evil.test/x']) expect(safeCheckoutUrl(url)).toBe(false);
  expect(validAppointmentQuote({ id: 'q', expiresAt: '2000-01-01', estimateOnly: false }, 'd', 'c')).toBe(false);
});

test('saved unconfirmed session can be resumed without claiming automatic reconciliation', async () => {
  mocks.status.mockResolvedValue(status({checkoutAvailable:true,attemptStatus:'unconfirmed',checkoutRecoverable:true}));
  mocks.checkout.mockRejectedValue(new Error('Verification still unavailable'));
  await render(); expect(button('Resume payment').disabled).toBe(false);
  expect(document.body.textContent).toContain('no second checkout will be created');
  await click('Resume payment'); expect(mocks.checkout).toHaveBeenCalledOnce();
});

test('missing session reference stays blocked and explains clinic recovery is needed', async () => {
  mocks.status.mockResolvedValue(status({checkoutAvailable:true,attemptStatus:'unconfirmed',checkoutRecoverable:false}));
  await render(); expect(button('Continue to payment').disabled).toBe(true);
  expect(document.body.textContent).toContain('Refreshing alone will not resolve this');
  expect(document.body.textContent).not.toContain('is being reconciled');
});

test('rescheduled surcharge requires acceptance and discloses replacement refund', async () => {
  mocks.status.mockResolvedValue(status({checkoutAvailable:true,attemptStatus:'ready',changeRequiresAcceptance:true,amountDueMinor:51000,remainingCreditMinor:50000,creditReturnMinor:50000,feeQuote:{amountMinor:51000,currency:'PHP',policyVersion:'changed-demo'}}));
  mocks.checkout.mockResolvedValue({appointmentId:'synthetic-booking',mode:'sandbox',checkoutUrl:'https://evil.example/blocked'});
  await render();expect(button('Resume payment').disabled).toBe(true);expect(document.body.textContent).toContain('earlier credit');
  await act(async()=>document.querySelector('input[type="checkbox"]').click());await click('Resume payment');
  expect(mocks.checkout).toHaveBeenCalledWith(expect.objectContaining({acceptedPolicyVersion:'changed-demo'}));
});

test('cancelled payment retains references and refund progress without checkout', async () => {
  mocks.status.mockResolvedValue(status({status:'cancelled',paymentStatus:'paid',paymentReferences:[{reference:'pay_synthetic',amountMinor:50000}],refunds:[{id:'refund',providerReference:'ref_synthetic',amountMinor:25000,state:'succeeded'}]}));
  await render();expect(document.body.textContent).toContain('pay_synthetic');expect(document.body.textContent).toContain('ref_synthetic');expect(document.body.textContent).toContain('Refund sent');expect(document.body.textContent).toContain('posting times may vary');expect(button('Continue to payment')).toBeUndefined();
});

test('competitive checkout has no countdown and a confirmed payment offers a receipt', async () => {
  mocks.status.mockResolvedValue(status({ payFirst: true, competitiveBooking: true, paymentDueAt: null }));
  await render();
  expect(document.body.textContent).toContain('The first verified payment secures this time.');
  expect(document.body.textContent).not.toContain('left to pay');
  mocks.status.mockResolvedValue(status({ competitiveBooking: true, status: 'confirmed', paymentStatus: 'paid' }));
  mocks.receipt.mockResolvedValue(new Blob(['%PDF'], { type: 'application/pdf' }));
  URL.createObjectURL = vi.fn(() => 'blob:receipt'); URL.revokeObjectURL = vi.fn();
  await act(async () => root.unmount()); root = createRoot(host); await render();
  expect(document.body.textContent).toContain('Your appointment is confirmed');
  await click('Download receipt'); expect(mocks.receipt).toHaveBeenCalledWith('synthetic-booking');
});

test('a competitive booking shows when to pay by, and a lost time explains the refund', async () => {
  mocks.status.mockResolvedValue(status({ payFirst: true, competitiveBooking: true, paymentDueAt: null, payBy: '2099-11-01T01:00:00Z' }));
  await render(); expect(document.body.textContent).toContain('Pay by Nov 1, 2099');
  mocks.status.mockResolvedValue(status({ status: 'declined', paymentStatus: 'paid', paymentResolution: 'slot_unavailable' }));
  await act(async () => root.unmount()); root = createRoot(host); await render();
  expect(document.body.textContent).toContain('This payment could not secure the selected time. A full refund was requested.');
});

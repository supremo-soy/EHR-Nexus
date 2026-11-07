import PaymentHistory from '../frontend-web/src/components/appointments/PaymentHistory.jsx';
import { financialTimestamp, sortFinancialHistory } from '../frontend-web/src/utils/financialDates.js';
import { beforeEach, afterEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
const mocks = vi.hoisted(() => ({ role:'Secretary', reconciliation:vi.fn(),check:vi.fn(),bind:vi.fn(),list:vi.fn(), preview:vi.fn(), refund:vi.fn(), slots:vi.fn(), quote:vi.fn(), change:vi.fn(), refresh:vi.fn(), retry:vi.fn(), saved:vi.fn(), close:vi.fn() }));
vi.mock('../frontend-web/src/context/AuthContext',()=>({useAuth:()=>({currentUser:{uid:'synthetic-secretary'},userRole:mocks.role})}));
vi.mock('../frontend-web/src/services/api',()=>({FrontendAPI:{getPaymentReconciliation:mocks.reconciliation,checkSavedCheckout:mocks.check,reconcileCheckout:mocks.bind,getPaymentWorklist:mocks.list,getAppointmentRefundPreview:mocks.preview,requestAppointmentRefund:mocks.refund,getDoctorAvailability:mocks.slots,createPaidRescheduleQuote:mocks.quote,reschedulePaidAppointment:mocks.change,refreshAppointmentRefund:mocks.refresh,retryAppointmentRefund:mocks.retry}}));
import SecretaryPayments from '../frontend-web/src/pages/secretary/SecretaryPayments';
import PaymentOperationModal from '../frontend-web/src/components/appointments/PaymentOperationModal';
let host,root;
const row={id:'booking',patientName:'Synthetic Patient',doctorName:'Synthetic Doctor',doctorId:'doctor',date:'2099-11-02',time:'09:00',revision:3,status:'confirmed',paymentStatus:'paid',remainingCreditMinor:50000,amountDueMinor:0,pendingRefundMinor:0,paymentReferences:[{reference:'pay_synthetic',amountMinor:50000}],refunds:[]};
const list=items=>({mode:'sandbox',checkoutAvailable:true,items,hasMore:false});
const button=text=>[...document.querySelectorAll('button')].find(node=>node.textContent.trim()===text);
const click=text=>act(async()=>button(text).click());
const fill=async(selector,value)=>act(async()=>{const node=document.querySelector(selector);Object.getOwnPropertyDescriptor(node.tagName==='TEXTAREA'?HTMLTextAreaElement.prototype:node.tagName==='SELECT'?HTMLSelectElement.prototype:HTMLInputElement.prototype,'value').set.call(node,value);node.dispatchEvent(new Event(node.tagName==='SELECT'?'change':'input',{bubbles:true}));});
const render=component=>act(async()=>root.render(component));
const modal=kind=>React.createElement(PaymentOperationModal,{row,kind,onClose:mocks.close,onSaved:mocks.saved});
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();mocks.role='Secretary';mocks.reconciliation.mockResolvedValue({mode:'sandbox',report:{},exceptions:[]});mocks.check.mockResolvedValue({checked:true});mocks.bind.mockResolvedValue({reconciled:true});mocks.list.mockResolvedValue(list([structuredClone(row)]));mocks.preview.mockResolvedValue({appointmentId:'booking',revision:3,amountMinor:25000,creditMinor:50000,refundPercent:50});mocks.slots.mockResolvedValue(['10:00']);host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();});

test('administrator can bind and verify an existing session while secretary cannot see that action',async()=>{
 await render(React.createElement(SecretaryPayments));await click('Manage payment');expect(button('Verify with PayMongo')).toBeUndefined();
 mocks.role='Administrator';await render(React.createElement(SecretaryPayments));
 await fill('[aria-label="Administrator checkout recovery"] input','cs_existing');await click('Verify with PayMongo');
 expect(mocks.bind).toHaveBeenCalledWith({appointmentId:'booking',sessionId:'cs_existing'});expect(mocks.check).toHaveBeenCalledWith('booking');
});

test('a failed provider verification remains visible and does not invent a successful payment',async()=>{
 mocks.role='Administrator';mocks.check.mockRejectedValueOnce(new Error('Provider details do not match'));
 await render(React.createElement(SecretaryPayments));await click('Manage payment');await click('Verify with PayMongo');
 expect(document.body.textContent).toContain('Provider details do not match');expect(mocks.refund).not.toHaveBeenCalled();
});

test('reconciliation distinguishes incomplete scans, accounting evidence and assigned exceptions',async()=>{
 mocks.reconciliation.mockResolvedValue({mode:'sandbox',report:{date:'2026-10-16',state:'running',checked:5,errors:1},hasMoreExceptions:true,exceptions:[{id:'issue',code:'unknown_checkout',ownerRole:'Administrator',appointmentId:'booking'}]});
 await render(React.createElement(SecretaryPayments));expect(document.body.textContent).toContain('Scan in progress');expect(document.body.textContent).toContain('Checkout ID needs administrator review');expect(document.body.textContent).toContain('first 50');expect(document.body.textContent).toContain('Bank settlement');
});

test('worklist exposes references and paid actions only inside a payment record',async()=>{
  await render(React.createElement(SecretaryPayments));expect(document.body.textContent).toContain('Payments & refunds');expect(button('Cancel & refund')).toBeUndefined();
  await click('Manage payment');expect(document.body.textContent).toContain('pay_synthetic');expect(button('Cancel & refund')).toBeDefined();expect(button('Reschedule paid visit')).toBeDefined();
});
test('outage has explicit retry instead of a false empty financial worklist',async()=>{
  mocks.list.mockRejectedValueOnce(new Error('Synthetic payment outage'));await render(React.createElement(SecretaryPayments));expect(document.body.textContent).toContain('Synthetic payment outage');expect(document.body.textContent).not.toContain('No sandbox payment records yet');await click('Retry payments');expect(button('Manage payment')).toBeDefined();
});
test('worklist search and attention filter operate on loaded records',async()=>{
  mocks.list.mockResolvedValue(list([structuredClone(row),{...row,id:'review',patientName:'Synthetic Review',status:'payment_review'}]));await render(React.createElement(SecretaryPayments));
  await fill('select[aria-label="Payment worklist filter"]','attention');expect(document.querySelectorAll('li')).toHaveLength(1);expect(document.body.textContent).toContain('Synthetic Review');
});
test('refund requires a reason, exact server review and explicit confirmation',async()=>{
  mocks.refund.mockResolvedValue({id:'operation',appointmentId:'booking'});await render(modal('refund'));await click('Review amounts');expect(mocks.preview).not.toHaveBeenCalled();
  await fill('textarea','Synthetic billing reason');await click('Review amounts');expect(mocks.preview).toHaveBeenCalledWith('booking','patient_cancellation');expect(button('Cancel & request refund').disabled).toBe(true);
  await act(async()=>document.querySelector('input[type="checkbox"]').click());await click('Cancel & request refund');expect(mocks.refund).toHaveBeenCalledWith(expect.objectContaining({appointmentId:'booking',expectedRefundMinor:25000,expectedRevision:3,kind:'patient_cancellation',idempotencyKey:expect.any(String)}));expect(mocks.saved).toHaveBeenCalledOnce();
});
test('uncertain refund response locks repeat submission until worklist recovery',async()=>{
  mocks.refund.mockRejectedValue(new Error('Synthetic network timeout'));await render(modal('refund'));await fill('textarea','Synthetic reason');await click('Review amounts');await act(async()=>document.querySelector('input[type="checkbox"]').click());await click('Cancel & request refund');expect(button('Cancel & request refund').disabled).toBe(true);expect(mocks.refund).toHaveBeenCalledOnce();expect(button('Edit')).toBeUndefined();
});
test('paid change shows exact charge and refund before consent and sends quote only',async()=>{
  mocks.quote.mockResolvedValue({id:'change-quote',appointmentId:'booking',date:'2099-11-04',time:'10:00',feeQuote:{amountMinor:51000},creditMinor:50000,chargeMinor:51000,refundMinor:50000,replacementCharge:true,expiresAt:'2099-11-03T00:00:00Z'});mocks.change.mockResolvedValue({id:'op',appointmentId:'booking'});
  await render(modal('reschedule'));await fill('input[type="date"]','2099-11-04');await act(async()=>document.querySelector('input[type="radio"]').click());await fill('textarea','Agreed synthetic change');await click('Review amounts');expect(document.body.textContent).toContain('below the provider');expect(document.body.textContent).toContain('510.00');expect(button('Confirm paid reschedule').disabled).toBe(true);await act(async()=>document.querySelector('input[type="checkbox"]').click());await click('Confirm paid reschedule');expect(mocks.change).toHaveBeenCalledWith({quoteId:'change-quote',idempotencyKey:expect.any(String),reason:'Agreed synthetic change',patientConsentConfirmed:true});
});
test('ambiguous provider refund needs a matching reference, never a blind retry',async()=>{
  mocks.list.mockResolvedValue(list([{...row,refunds:[{id:'unknown',amountMinor:25000,state:'unconfirmed'}]}]));await render(React.createElement(SecretaryPayments));await click('Manage payment');expect(button('Check provider status').disabled).toBe(true);expect(button('Review retry')).toBeUndefined();expect(document.body.textContent).toContain('never submit another refund');
});
test('failed refund retry needs a separate review confirmation',async()=>{
  mocks.list.mockResolvedValue(list([{...row,refunds:[{id:'failed',amountMinor:25000,state:'failed'}]}]));mocks.retry.mockResolvedValue({id:'retry'});await render(React.createElement(SecretaryPayments));await click('Manage payment');await click('Review retry');expect(mocks.retry).not.toHaveBeenCalled();await click('Confirm refund retry');expect(mocks.retry).toHaveBeenCalledWith('failed');
});


test('payment and refund histories show newest original event dates first and unknown dates last',async()=>{
 const payments=[{reference:'old',paidAt:'2026-01-01T00:00:00Z',verifiedAt:'2099-01-01T00:00:00Z'},{reference:'unknown',paidAt:'not a date',updatedAt:'2099-01-01T00:00:00Z'},{reference:'tie',createdAt:'2026-02-01T00:00:00Z'},{reference:'new',paidAt:'2026-02-01T00:00:00Z'}].map(item=>({...item,amountMinor:100}));
 const refunds=[{id:'old',createdAt:'2026-01-01T00:00:00Z',availableAt:'2099-01-01T00:00:00Z'},{id:'unknown',updatedAt:'2099-01-01T00:00:00Z'},{id:'tie',createdAt:'2026-02-01T00:00:00Z'},{id:'new',createdAt:'2026-02-01T00:00:00Z'}].map(item=>({...item,providerReference:item.id,amountMinor:100,state:'queued'}));
 await render(React.createElement(PaymentHistory,{details:{paymentReferences:payments,refunds}}));
 const lists=document.querySelectorAll('ul');
 expect([...lists[0].querySelectorAll('li code')].map(node=>node.textContent)).toEqual(['new','tie','old','unknown']);
 expect([...lists[1].querySelectorAll('li code')].map(node=>node.textContent)).toEqual(['new','tie','old','unknown']);
 expect(document.body.textContent).toContain('Transaction:');expect(document.body.textContent).toContain('Requested:');expect(document.body.textContent).toContain('Date not recorded');
 expect(payments[0].reference).toBe('old');expect(refunds[0].id).toBe('old');
});

test('financial timestamp normalization does not use the host timezone or invent dates',()=>{
 const expected=Date.parse('2026-10-30T16:00:00Z');
 for(const value of ['2026-10-31T00:00:00+08:00','2026-10-30T16:00:00Z','2026-10-30T16:00:00'])expect(financialTimestamp(value)).toBe(expected);
 for(const value of [undefined,null,false,'bad','2026-02-30T00:00:00Z','2026-10-31T24:00:00Z'])expect(financialTimestamp(value)).toBeNull();
 expect(sortFinancialHistory([{id:'unknown',availableAt:'2099-01-01'},{id:'known',createdAt:'2026-01-01'}],'refund').map(row=>row.id)).toEqual(['known','unknown']);
});

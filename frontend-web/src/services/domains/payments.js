// payments endpoints. Transport, session identity and response checks are shared.
import {BASE_URL,getAuthHeaders,requestJson,checkedJson} from '../transport';
export const paymentsAPI = {
  downloadPaymentReceipt: async id => {
    const response = await requestJson(`${BASE_URL}/payments/appointments/${encodeURIComponent(id)}/receipt`, { headers: await getAuthHeaders() });
    if (!response.ok) await checkedJson(response);
    const blob = await response.blob();
    if (blob.type !== 'application/pdf') throw new Error('The receipt could not be read.');
    return blob;
  },
  checkSavedCheckout: async appointmentId => (await checkedJson(await requestJson(`${BASE_URL}/payments/reconciliation/check`, {method:'POST',headers:await getAuthHeaders(),body:JSON.stringify({appointmentId})}))).data,
  reconcileCheckout: async data => (await checkedJson(await requestJson(`${BASE_URL}/payments/reconcile`, {method:'POST',headers:await getAuthHeaders(),body:JSON.stringify(data)}))).data,
  getPaymentWorklist: async cursor => (await checkedJson(await requestJson(`${BASE_URL}/payments/worklist${cursor ? '?cursor=' + encodeURIComponent(cursor) : ''}`, { headers: await getAuthHeaders() }))).data,
  getAppointmentRefundPreview: async (id, kind) => (await checkedJson(await requestJson(`${BASE_URL}/payments/appointments/${encodeURIComponent(id)}/refund-preview?kind=${encodeURIComponent(kind)}`, { headers: await getAuthHeaders() }))).data,
  requestAppointmentRefund: async data => (await checkedJson(await requestJson(`${BASE_URL}/payments/refunds`, { method: 'POST', headers: await getAuthHeaders(), body: JSON.stringify(data) }))).data,
  refreshAppointmentRefund: async (id, providerRefundId) => (await checkedJson(await requestJson(`${BASE_URL}/payments/refunds/${encodeURIComponent(id)}/refresh`, { method: 'POST', headers: await getAuthHeaders(), body: JSON.stringify(providerRefundId ? {providerRefundId} : {}) }))).data,
  retryAppointmentRefund: async id => (await checkedJson(await requestJson(`${BASE_URL}/payments/refunds/${encodeURIComponent(id)}/retry`, { method: 'POST', headers: await getAuthHeaders(), body: '{}' }))).data,
  createPaidRescheduleQuote: async (id, data) => (await checkedJson(await requestJson(`${BASE_URL}/payments/appointments/${encodeURIComponent(id)}/reschedule-quote`, { method: 'POST', headers: await getAuthHeaders(), body: JSON.stringify(data) }))).data,
  reschedulePaidAppointment: async data => (await checkedJson(await requestJson(`${BASE_URL}/payments/reschedules`, { method: 'POST', headers: await getAuthHeaders(), body: JSON.stringify(data) }))).data,
  createAppointmentQuote: async data => (await checkedJson(await requestJson(`${BASE_URL}/payments/quotes`, { method: 'POST', headers: await getAuthHeaders(), body: JSON.stringify(data) }))).data,
  getAppointmentPayment: async (id, verify = false) => (await checkedJson(await requestJson(`${BASE_URL}/payments/appointments/${encodeURIComponent(id)}${verify ? '/refresh' : ''}`, { method: verify ? 'POST' : 'GET', headers: await getAuthHeaders() }))).data,
  createAppointmentCheckout: async data => (await checkedJson(await requestJson(`${BASE_URL}/payments/checkout`, { method: 'POST', headers: await getAuthHeaders(), body: JSON.stringify(data) }))).data,
  getAppointmentPaymentPreview: async ({ doctorId, clinicName }) => {
    const query = new URLSearchParams({ doctorId, clinicName, serviceId: 'consultation' });
    const result = await checkedJson(await requestJson(`${BASE_URL}/payments/preview?${query}`, { headers: await getAuthHeaders() }));
    return result.data;
  }
};

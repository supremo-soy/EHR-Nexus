import {reportClientFailure} from '../clientDiagnostics';
// administration endpoints. Transport, session identity and response checks are shared.
import {BASE_URL,getAuthHeaders,requestJson,checkedJson} from '../transport';
const read = async path => checkedJson(await requestJson(`${BASE_URL}${path}`, {headers:await getAuthHeaders()}));
const write = async (method, path, data) => checkedJson(await requestJson(`${BASE_URL}${path}`, {method, headers:await getAuthHeaders(), body:JSON.stringify(data ?? {})}));
const at = value => encodeURIComponent(value);
export const administrationAPI = {
  // Public form: no account, no sign-in headers.
  submitClinicRegistration: async data => (await checkedJson(await requestJson(`${BASE_URL}/clinic/registrations`, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)}))).data,
  // EHR Nexus administrator
  getClinicRegistrations: async () => (await read('/admin/clinic-registrations')).data,
  reviewClinicRegistration: async (id,data) => (await write('POST', `/admin/clinic-registrations/${at(id)}/review`, data)).data,
  inviteClinicAdministrator: async (id,data) => (await write('POST', `/admin/clinics/${at(id)}/administrator`, data)).data,
  manageClinicAdministratorInvitation: async (id,data) => (await write('POST', `/admin/clinic-admin-invitations/${at(id)}/actions`, data)).data,
  getSubscriptions: async () => (await read('/admin/subscriptions')).data,
  getClinicDetail: async id => (await read(`/admin/clinics/${at(id)}`)).data,
  adminSubscriptionReceipt: async id => {
    const response = await requestJson(`${BASE_URL}/admin/subscription-payments/${at(id)}/receipt`,{headers:await getAuthHeaders()});
    if (!response.ok) await checkedJson(response);
    const file = await response.blob();
    if (file.type !== 'application/pdf') throw new Error('Receipt unavailable.');
    return file;
  },
  changeSubscription: async (id,data) => (await write('POST', `/admin/subscriptions/${at(id)}/actions`, data)).data,
  // Doctor and secretary
  getClinicSubscriptionNotices: async () => (await read('/profile/clinic-subscriptions')).data,
  // Clinic administrator
  getClinicSubscription: async () => (await read('/clinic/subscription')).data,
  startSubscriptionCheckout: async data => (await write('POST', '/clinic/subscription/checkout', data)).data,
  subscriptionReceipt: async id => {
    const response = await requestJson(`${BASE_URL}/clinic/subscription/payments/${at(id)}/receipt`,{headers:await getAuthHeaders()});
    if (!response.ok) await checkedJson(response);
    const file = await response.blob();
    if (file.type !== 'application/pdf') throw new Error('Receipt unavailable.');
    return file;
  },
  checkSubscriptionPayment: async attemptId => (await write('POST', '/clinic/subscription/check-payment', attemptId ? { attemptId } : {})).data,
  getClinicOverview: async () => (await read('/clinic/details')).data,
  saveClinicOverview: async data => (await write('PUT', '/clinic/details', data)).data,
  getClinicActivity: async () => (await read('/clinic/activity')).data,
  getClinicTeam: async () => read('/clinic/team'),
  getClinicPatientAccounts: async () => (await read('/clinic/patient-accounts')).data,
  updateClinicPatientAccess: async (id,data) => write('PATCH', `/clinic/patient-accounts/${at(id)}`, data),
  updateClinicStaffAccess: async (id,data) => write('PATCH', `/clinic/team/${at(id)}`, data),
  removeClinicDoctor: async (id,data) => write('POST', `/clinic/team/${at(id)}/remove`, data),
  getClinicDoctorInvitations: async () => (await read('/clinic/doctor-invitations')).data,
  inviteClinicDoctor: async data => (await write('POST', '/clinic/doctor-invitations', data)).data,
  manageClinicDoctorInvitation: async (id,data) => (await write('POST', `/clinic/doctor-invitations/${at(id)}/actions`, data)).data,
  getClinicSecretaryInvitations: async () => (await read('/clinic/secretary-invitations')).data,
  inviteClinicSecretary: async data => (await write('POST', '/clinic/secretary-invitations', data)).data,
  manageClinicSecretaryInvitation: async (id,data) => (await write('POST', `/clinic/secretary-invitations/${at(id)}/actions`, data)).data,
  getClinicDoctorRequests: async () => (await read('/clinic/doctor-requests')).data,
  askDoctorToJoin: async data => (await write('POST', '/clinic/doctor-requests', data)).data,
  cancelDoctorRequest: async id => (await write('POST', `/clinic/doctor-requests/${at(id)}/cancel`)).data,
  // Doctor: answer a clinic that asked them to join
  getClinicRequests: async () => (await read('/doctors/clinic-requests')).data,
  answerClinicRequest: async (id,data) => (await write('POST', `/doctors/clinic-requests/${at(id)}`, data)).data,
  getRegisteredClinics: async () => (await checkedJson(await requestJson(`${BASE_URL}/admin/clinics`, {headers:await getAuthHeaders()}))).data,
  registerClinic: async data => (await checkedJson(await requestJson(`${BASE_URL}/admin/clinics`, {method:'POST', headers:await getAuthHeaders(), body:JSON.stringify(data)}))).data,
  getDoctorInvitations: async () => (await checkedJson(await requestJson(`${BASE_URL}/admin/doctor-invitations`, {headers:await getAuthHeaders()}))).data,
  manageDoctorInvitation: async (id,data) => (await checkedJson(await requestJson(`${BASE_URL}/admin/doctor-invitations/${encodeURIComponent(id)}/actions`, {method:'POST', headers:await getAuthHeaders(), body:JSON.stringify(data)}))).data,
  getSecretaryInvitations: async () => checkedJson(await requestJson(`${BASE_URL}/doctors/secretary-invitations`,{headers:await getAuthHeaders()})),
  manageSecretaryInvitation: async (id,data) => checkedJson(await requestJson(`${BASE_URL}/doctors/secretary-invitations/${encodeURIComponent(id)}/actions`,{method:'POST',headers:await getAuthHeaders(),body:JSON.stringify(data)})),
  adminGetOperationalAlerts: async () => (await checkedJson(await requestJson(`${BASE_URL}/admin/operations/alerts`,{headers:await getAuthHeaders()}))).data,
  adminAcknowledgeOperationalAlert: async (id,expectedRevision) => (await checkedJson(await requestJson(`${BASE_URL}/admin/operations/alerts/${encodeURIComponent(id)}/acknowledge`,{method:'POST',headers:await getAuthHeaders(),body:JSON.stringify({expectedRevision})}))).data,
  adminExportAuditLogs: async ids => checkedJson(await requestJson(`${BASE_URL}/admin/audit-exports`,{method:'POST',headers:await getAuthHeaders(),body:JSON.stringify({ids})})),
  getSecretaries: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/doctors/secretaries`, { headers });
      const data = await checkedJson(response);
      return data.data;
    } catch (error) {
      reportClientFailure('administration',error);
      throw error;
    }
  },
  createSecretary: async (secretaryData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/doctors/create-secretary`, {
        method: 'POST',
        headers,
        body: JSON.stringify(secretaryData)
      });
      return await checkedJson(response);
    } catch (error) {
      reportClientFailure('administration',error);
      throw error;
    }
  },
  adminGetOperations: async () => {
    const headers = await getAuthHeaders();
    const response = await requestJson(`${BASE_URL}/admin/operations`, {headers});
    return checkedJson(response);
  },
  adminGetAccountRecovery: async () => (await checkedJson(await requestJson(`${BASE_URL}/admin/account-recovery`, {headers:await getAuthHeaders()}))).data,
  adminReconcileAccount: async (id,data) => (await checkedJson(await requestJson(`${BASE_URL}/admin/account-recovery/${encodeURIComponent(id)}/reconcile`, {method:'POST',headers:await getAuthHeaders(),body:JSON.stringify(data)}))).data,
  adminGetUsers: async role => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/admin/users${role ? '?' + new URLSearchParams({ role }) : ''}`, { headers });
      const json = await checkedJson(response);
      return json.data || json;
    } catch (error) {
      reportClientFailure('administration',error);
      throw error;
    }
  },
  adminGetAuditLogs: async (filters = {}) => {
    try {
      const headers = await getAuthHeaders();
      const params = new URLSearchParams({limit:String(filters.limit || 50)});
      if (filters.userId) params.set('userId', filters.userId);
      if (filters.action) params.set('action', filters.action);
      const url = `${BASE_URL}/admin/audit-logs?${params}`;

      const response = await requestJson(url, { headers });
      const json = await checkedJson(response);
      return json.data || json;
    } catch (error) {
      reportClientFailure('administration',error);
      throw error;
    }
  },
  adminCreateUser: async (userData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/admin/users`, {
        method: 'POST',
        headers,
        body: JSON.stringify(userData)
      });

      return await checkedJson(response);
    } catch (error) {
      reportClientFailure('administration',error);
      throw error;
    }
  },
  adminUpdateUser: async (uid, updates) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/admin/users/${encodeURIComponent(uid)}`, {
        method: 'PATCH',
        headers,
        body: JSON.stringify(updates)
      });
      return await checkedJson(response);
    } catch (error) {
      reportClientFailure('administration',error);
      throw error;
    }
  }
};

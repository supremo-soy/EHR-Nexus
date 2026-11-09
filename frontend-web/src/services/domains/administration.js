import {reportClientFailure} from '../clientDiagnostics';
// administration endpoints. Transport, session identity and response checks are shared.
import {BASE_URL,getAuthHeaders,requestJson,checkedJson} from '../transport';
export const administrationAPI = {
  getRegisteredClinics: async () => (await checkedJson(await requestJson(`${BASE_URL}/admin/clinics`, {headers:await getAuthHeaders()}))).data,
  registerClinic: async data => (await checkedJson(await requestJson(`${BASE_URL}/admin/clinics`, {method:'POST', headers:await getAuthHeaders(), body:JSON.stringify(data)}))).data,
  getDoctorInvitations: async () => (await checkedJson(await requestJson(`${BASE_URL}/admin/doctor-invitations`, {headers:await getAuthHeaders()}))).data,
  inviteDoctor: async data => (await checkedJson(await requestJson(`${BASE_URL}/admin/doctor-invitations`, {method:'POST', headers:await getAuthHeaders(), body:JSON.stringify(data)}))).data,
  manageDoctorInvitation: async (id,data) => (await checkedJson(await requestJson(`${BASE_URL}/admin/doctor-invitations/${encodeURIComponent(id)}/actions`, {method:'POST', headers:await getAuthHeaders(), body:JSON.stringify(data)}))).data,
  assignDoctorClinic: async (id,data) => checkedJson(await requestJson(`${BASE_URL}/admin/doctors/${encodeURIComponent(id)}/clinics`, {method:'POST', headers:await getAuthHeaders(), body:JSON.stringify(data)})),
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
  adminGetUsers: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/admin/users`, { headers });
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

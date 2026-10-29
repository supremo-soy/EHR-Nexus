import {reportClientFailure} from '../clientDiagnostics';
// patients endpoints. Transport, session identity and response checks are shared.
import {BASE_URL,getAuthHeaders,requestJson,checkedJson} from '../transport';
export const patientsAPI = {
  getPatientInvitation: async id => checkedJson(await requestJson(`${BASE_URL}/patients/${encodeURIComponent(id)}/portal-invitation`, { headers: await getAuthHeaders() })),
  sendPatientInvitation: async id => checkedJson(await requestJson(`${BASE_URL}/patients/${encodeURIComponent(id)}/portal-invitation`, { method: 'POST', headers: await getAuthHeaders(), body: '{}' })),
  managePatientInvitation: async (id, data) => checkedJson(await requestJson(`${BASE_URL}/patients/${encodeURIComponent(id)}/portal-invitation`, { method: 'PUT', headers: await getAuthHeaders(), body: JSON.stringify(data) })),
  getPatients: async (params = {}) => {
    try {
      const headers = await getAuthHeaders();
      let url = `${BASE_URL}/patients/`;
      if (params && Object.keys(params).length > 0) {
        const query = new URLSearchParams();
        if (params.search) query.append('search', params.search);
        if (params.status && params.status !== 'All') query.append('status', params.status);
        if (params.gender && params.gender !== 'All') query.append('gender', params.gender.toLowerCase());
        if (params.includeArchived) query.append('includeArchived', 'true');
        if (params.pageSize) query.append('pageSize', params.pageSize);
        if (params.startAfter) query.append('startAfter', params.startAfter);
        if (params.paginate) query.append('paginate', 'true');
        const qs = query.toString();
        if (qs) url += `?${qs}`;
      }
      const response = await requestJson(url, { headers });
      return await checkedJson(response);
    } catch (error) {
      reportClientFailure('patients',error);
      throw error;
    }
  },
  getPatient: async (patientId) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/patients/${patientId}`, { headers });
      return await checkedJson(response);
    } catch (error) {
      reportClientFailure('patients',error);
      throw error;
    }
  },
  createPatient: async (patientData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/patients/`, {
        method: 'POST',
        headers,
        body: JSON.stringify(patientData)
      });
      const result = await checkedJson(response);
      window.dispatchEvent(new Event('ehr-patients-changed'));
      return result;
    } catch (error) {
      reportClientFailure('patients',error);
      throw error;
    }
  },
  updatePatient: async (patientId, patientData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/patients/${patientId}`, {
        method: 'PUT',
        headers,
        body: JSON.stringify(patientData)
      });
      const result = await checkedJson(response);
      window.dispatchEvent(new Event('ehr-patients-changed'));
      return result;
    } catch (error) {
      reportClientFailure('patients',error);
      throw error;
    }
  }
};

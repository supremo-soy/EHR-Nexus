import {reportClientFailure} from '../clientDiagnostics';
// accounts endpoints. Transport, session identity and response checks are shared.
import {BASE_URL,getAuthHeaders,requestJson,checkedJson,ApiError,auth,browserSessionHeader} from '../transport';
export const accountsAPI = {
  getClinicDetails: async () => (await checkedJson(await requestJson(BASE_URL + '/profile/clinic-details', { headers: await getAuthHeaders() }))).data,
  saveClinicDetails: async (id, data) => (await checkedJson(await requestJson(BASE_URL + '/profile/clinic-details/' + encodeURIComponent(id), { method: 'PUT', headers: await getAuthHeaders(), body: JSON.stringify(data) }))).data,
  getPatientSettings: async () => checkedJson(await requestJson(BASE_URL + '/profile/patient-details', { headers: await getAuthHeaders() })),
  getDoctorSettings: async () => checkedJson(await requestJson(BASE_URL + '/profile/doctor-details', { headers: await getAuthHeaders() })),
  saveDoctorSettings: async data => checkedJson(await requestJson(BASE_URL + '/profile/doctor-details', { method: 'PUT', headers: await getAuthHeaders(), body: JSON.stringify(data) })),
  savePatientSettings: async data => checkedJson(await requestJson(BASE_URL + '/profile/patient-details', { method: 'PUT', headers: await getAuthHeaders(), body: JSON.stringify(data) })),
  getAccount: async () => checkedJson(await requestJson(`${BASE_URL}/account`, { headers: await getAuthHeaders() })),
  saveAccount: async data => checkedJson(await requestJson(`${BASE_URL}/account`, { method: 'PUT', headers: await getAuthHeaders(), body: JSON.stringify(data) })),
  uploadAccountPhoto: async (file, revision) => {
    const headers = await getAuthHeaders(); delete headers['Content-Type'];
    const body = new FormData(); body.append('file', file); body.append('expectedRevision', revision);
    return checkedJson(await requestJson(`${BASE_URL}/account/photo`, { method: 'POST', headers, body }));
  },
  registerBrowserSession: async sessionKey => {
    const owner = auth.currentUser;
    if (!owner) throw new ApiError('Sign in to establish a browser session.', 401);
    const token = await owner.getIdToken();
    if (auth.currentUser !== owner) throw new ApiError('Account changed.', 401);
    return checkedJson(await requestJson(`${BASE_URL}/account/sessions`, { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }, body: JSON.stringify({ sessionKey }) }));
  },
  getBrowserSessions: async () => checkedJson(await requestJson(`${BASE_URL}/account/sessions`, { headers: await getAuthHeaders() })),
  endBrowserSession: async id => checkedJson(await requestJson(`${BASE_URL}/account/sessions/${encodeURIComponent(id)}`, { method: 'DELETE', headers: await getAuthHeaders() })),
  endCurrentBrowserSession: async () => {
    const owner = auth.currentUser; const key = browserSessionHeader(owner?.uid);
    if (!owner || !key) return;
    const token = await owner.getIdToken();
    return checkedJson(await requestJson(`${BASE_URL}/account/sessions/current`, { method: 'DELETE', timeoutMs: 15000, headers: { Authorization: `Bearer ${token}`, 'X-Web-Session': key } }));
  },
  reportProblem: async data => checkedJson(await requestJson(`${BASE_URL}/account/issues`, { method: 'POST', headers: await getAuthHeaders(), body: JSON.stringify(data) })),
  getProblemReports: async () => checkedJson(await requestJson(`${BASE_URL}/account/issues`, { headers: await getAuthHeaders() })),
  resolveProblemReport: async (id, status) => checkedJson(await requestJson(`${BASE_URL}/account/issues/${encodeURIComponent(id)}`, { method: 'PUT', headers: await getAuthHeaders(), body: JSON.stringify({ status }) })),
  getNotifications: async (options) => {
    try {
      const headers = await getAuthHeaders();
      const query = options ? `?${new URLSearchParams({pageSize: String(options.pageSize || 50), ...(options.cursor ? {cursor:options.cursor} : {}), ...(options.newerThan ? {newerThan:options.newerThan} : {})})}` : '';
      const response = await requestJson(`${BASE_URL}/notifications${query}`, { headers });
      return await checkedJson(response);
    } catch (error) {
      reportClientFailure('accounts',error);
      throw error;
    }
  },
  markNotificationRead: async (notificationId) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/notifications/${notificationId}/read`, {
        method: 'PUT',
        headers
      });
      return await checkedJson(response);
    } catch (error) {
      reportClientFailure('accounts',error);
      throw error;
    }
  },
  markAllNotificationsRead: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/notifications/read-all`, {
        method: 'PUT',
        headers
      });
      return await checkedJson(response);
    } catch (error) {
      reportClientFailure('accounts',error);
      throw error;
    }
  },
  getProfile: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/profile`, {
        headers,
        cache: 'no-store'
      });

      return await checkedJson(response);
    } catch (error) {
      reportClientFailure('accounts',error);
      throw error;
    }
  },
  updateProfile: async (profileData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/profile`, {
        method: 'POST',
        headers,
        body: JSON.stringify(profileData)
      });
      return await checkedJson(response);
    } catch (error) {
      reportClientFailure('accounts',error);
      throw error;
    }
  }
};

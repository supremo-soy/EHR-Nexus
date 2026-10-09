import { auth } from '../lib/firebase';

const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:5000/api/v1';

const getAuthHeaders = async () => {
  if (auth?.authStateReady) {
    try {
      await auth.authStateReady();
    } catch {
      // Fallback if authStateReady rejects
    }
  } else if (!auth.currentUser) {
    await new Promise(resolve => setTimeout(resolve, 300));
  }
  if (!auth.currentUser) return {};
  const token = await auth.currentUser.getIdToken();
  return {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${token}`
  };
};

const getDraftHeaders = async (ownerId) => {
  // Bind note content to the identity that created this workspace. A delayed
  // save must not acquire the next account's token during shared-browser use.
  const owner = auth.currentUser;
  if (!ownerId || owner?.uid !== ownerId) throw new Error('Draft account changed. Sign in again before saving.');
  const token = await owner.getIdToken();
  if (auth.currentUser?.uid !== ownerId) throw new Error('Draft account changed. Sign in again before saving.');
  return { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` };
};

const soapFields = (source = {}) => Object.fromEntries(['subjective', 'objective', 'assessment', 'plan'].map(key => [key, source[key] || '']));
const consultationPayload = data => ({ ...data, soap: soapFields(data.soap),
  ...(data.soap?.revision !== undefined ? { expectedRevision: data.soap.revision } : {}) });
export class ApiError extends Error {
  constructor(message, status = 0) { super(message); this.name = 'ApiError'; this.status = status; }
}
const pendingResponses = new WeakMap();
const requestTimeout = () => new ApiError('The request timed out. Its result is unconfirmed. Reload records before repeating a change.', 408);
const consumeResponse = async (response, consume) => {
  const pending = pendingResponses.get(response);
  try { return await consume(); }
  catch (error) {
    if (pending?.controller.signal.aborted) throw requestTimeout();
    throw error;
  } finally {
    if (pending) clearTimeout(pending.timer);
    pendingResponses.delete(response);
  }
};
export const checkedJson = async response => consumeResponse(response, async () => {
  let result;
  try { result = typeof response.text === 'function' ? JSON.parse(await response.text()) : await response.json(); }
  catch {
    if (!response.ok) throw new ApiError(response.status === 403 ? 'Access denied.' : 'Service unavailable. Please retry.', response.status);
    throw new ApiError('The service returned an unreadable response. Please retry.', response.status);
  }
  if (!response.ok) throw new ApiError(result?.message || 'Request failed. Please retry.', response.status);
  return result;
});

const requestJson = async (url, options = {}) => {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), options.method && options.method !== 'GET' ? 60000 : 20000);
  try {
    const response = await fetch(url, { ...options, signal: controller.signal });
    // Fetch resolves at headers; keep the deadline active until the body is read.
    pendingResponses.set(response, { controller, timer });
    return response;
  }
  catch (error) {
    clearTimeout(timer);
    if (controller.signal.aborted) throw requestTimeout();
    if (error instanceof TypeError) {
      throw new ApiError('Cannot connect to the backend API. Check that the EHR Nexus Backend is running and your connection is available. Then retry.');
    }
    throw error;
  }
};

export const FrontendAPI = {
  reviewAIFeedback: async (id, data) => checkedJson(await requestJson(`${BASE_URL}/ai/feedback/${encodeURIComponent(id)}/review`, {
    method: 'POST', headers: await getAuthHeaders(), body: JSON.stringify(data)
  })),
  reviewPrescribing: async (patientId, medications, patientUpdate = {}) => {
    const response = await requestJson(`${BASE_URL}/ai/medication-check`, { method: 'POST', headers: await getAuthHeaders(),
      body: JSON.stringify({ patientId, new_medications: medications, patientUpdate }) });
    return checkedJson(response);
  },
  getClinicalDraft: async (patientId, ownerId) => {
    const headers = await getDraftHeaders(ownerId);
    const response = await requestJson(`${BASE_URL}/patients/${encodeURIComponent(patientId)}/draft`, { headers });
    return checkedJson(response);
  },
  saveClinicalDraft: async (patientId, formData, ownerId, expectedRevision = 0) => {
    const headers = await getDraftHeaders(ownerId);
    const response = await requestJson(`${BASE_URL}/patients/${encodeURIComponent(patientId)}/draft`, {
      method: 'PUT', headers, body: JSON.stringify({ formData, expectedRevision })
    });
    return checkedJson(response);
  },
  deleteClinicalDraft: async (patientId, ownerId, expectedRevision = 0) => {
    const headers = await getDraftHeaders(ownerId);
    const response = await requestJson(`${BASE_URL}/patients/${encodeURIComponent(patientId)}/draft?expectedRevision=${expectedRevision}`, { method: 'DELETE', headers });
    return checkedJson(response);
  },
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
      console.error(error);
      throw error;
    }
  },

  getPatient: async (patientId) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/patients/${patientId}`, { headers });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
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
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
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
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  getAppointments: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/appointments/`, { headers });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  createAppointment: async (appointmentData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/appointments/`, {
        method: 'POST',
        headers,
        body: JSON.stringify(appointmentData)
      });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  updateAppointment: async (appointmentId, updateData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/appointments/${appointmentId}`, {
        method: 'PUT',
        headers,
        body: JSON.stringify(updateData)
      });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  deleteAppointment: async (appointmentId) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/appointments/${appointmentId}`, {
        method: 'DELETE',
        headers
      });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  getRequests: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/requests/`, { headers });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  getSecretaries: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/doctors/secretaries`, { headers });
      const data = await checkedJson(response);
      return data.data;
    } catch (error) {
      console.error(error);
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
      console.error(error);
      throw error;
    }
  },

  createRequest: async (requestData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/requests/`, {
        method: 'POST',
        headers,
        body: JSON.stringify(requestData)
      });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  updateRequest: async (requestId, updateData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/requests/${requestId}`, {
        method: 'PUT',
        headers,
        body: JSON.stringify(updateData)
      });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  uploadFile: async (file) => {
    try {
      const headers = await getAuthHeaders();
      const formData = new FormData();
      formData.append('file', file);
      const response = await requestJson(`${BASE_URL}/upload/`, {
        method: 'POST',
        headers: {
          'Authorization': headers.Authorization
        },
        body: formData
      });

      return await checkedJson(response);
    } catch (error) {
      console.error('File upload error:', error);
      throw error;
    }
  },

  getConsultations: async (patientId) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/consultations/${patientId}`, { headers });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  getDoctorConsultations: async (startDate, endDate) => {
    try {
      const headers = await getAuthHeaders();
      let url = `${BASE_URL}/consultations/history`;
      const params = new URLSearchParams();
      if (startDate) params.append('startDate', startDate);
      if (endDate) params.append('endDate', endDate);
      if (params.toString()) url += `?${params.toString()}`;

      const response = await requestJson(url, { headers });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  updateConsultation: async (consultationId, updateData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/consultations/${consultationId}`, {
        method: 'PUT',
        headers,
        body: JSON.stringify(consultationPayload(updateData))
      });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  createConsultation: async (consultationData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/consultations/`, {
        method: 'POST',
        headers,
        body: JSON.stringify(consultationPayload(consultationData))
      });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  appendConsultationAddendum: async (id, text, idempotencyKey) => checkedJson(await requestJson(`${BASE_URL}/consultations/${id}/addenda`, {
    method: 'POST', headers: await getAuthHeaders(), body: JSON.stringify({ text, idempotencyKey })
  })),
  completeEncounter: async (command, ownerId) => {
    const headers = await getDraftHeaders(ownerId);
    const response = await requestJson(`${BASE_URL}/consultations/complete`, {
      method: 'POST', headers, body: JSON.stringify(command)
    });
    return checkedJson(response);
  },
  generateOrderDocument: async orderId => checkedJson(await requestJson(`${BASE_URL}/orders/${orderId}/document`, {
    method: 'POST', headers: await getAuthHeaders()
  })),
  reviewLabResult: async (id, data) => checkedJson(await requestJson(`${BASE_URL}/laboratory/${id}/review`, {
    method: 'POST', headers: await getAuthHeaders(), body: JSON.stringify(data)
  })),
  finalizeConsultation: async (consultationId) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/consultations/${consultationId}/finalize`, {
        method: 'POST',
        headers
      });

      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  getDashboardData: async () => checkedJson(await requestJson(`${BASE_URL}/dashboard`, { headers: await getAuthHeaders() })),

  getLaboratoryResults: async (patientId) => {
    try {
      const headers = await getAuthHeaders();
      const url = patientId ? `${BASE_URL}/laboratory?patientId=${patientId}` : `${BASE_URL}/laboratory`;
      const response = await requestJson(url, { headers });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  uploadLabResult: async (labData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/laboratory`, {
        method: 'POST',
        headers,
        body: JSON.stringify(labData)
      });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  extractLabDocument: async (textOrPayload) => {
    try {
      const headers = await getAuthHeaders();
      const payload = typeof textOrPayload === 'string' ? { text: textOrPayload } : textOrPayload;
      const response = await requestJson(`${BASE_URL}/upload/extract-labs`, {
        method: 'POST',
        headers,
        body: JSON.stringify(payload)
      });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  getOrders: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/orders`, { headers });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  createOrder: async (orderData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/orders`, {
        method: 'POST',
        headers,
        body: JSON.stringify(orderData)
      });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  updateOrder: async (orderId, updateData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/orders/${orderId}`, {
        method: 'PUT',
        headers,
        body: JSON.stringify(updateData)
      });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  uploadLabOrderResult: async (orderId, file, notes = '') => {
    try {
      const uploadRes = await FrontendAPI.uploadFile(file);
      return checkedJson(await requestJson(`${BASE_URL}/orders/${orderId}/results`, {
        method: 'POST', headers: await getAuthHeaders(),
        body: JSON.stringify({ fileUrl: uploadRes.url, filename: uploadRes.filename, notes })
      }));
    } catch (error) {
      console.error('Error uploading lab order result:', error);
      throw error;
    }
  },

  getMedications: async (patientId) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/medications/${patientId}`, { headers });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  createMedication: async (medData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/medications/`, {
        method: 'POST',
        headers,
        body: JSON.stringify(medData)
      });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  updateMedication: async (medId, updateData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/medications/${medId}`, {
        method: 'PUT',
        headers,
        body: JSON.stringify(updateData)
      });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  getNotifications: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/notifications`, { headers });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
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
      console.error(error);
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
      console.error(error);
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
      console.error(error);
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
      console.error(error);
      throw error;
    }
  },

  correlateDiagnostics: async (patientData, historyData, currentData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/ai/correlate`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ patient: patientData, history: historyData, current: currentData })
      });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  generateAISuggestion: async (field, patientData, soapData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/ai/suggest`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ field, patient: patientData, soap: soapData })
      });
      const data = await checkedJson(response);
      if (data.taskId) {
        for (let attempt = 0; attempt < 60; attempt++) {
          await new Promise(resolve => setTimeout(resolve, 1000));
          const task = await FrontendAPI.getTaskStatus(data.taskId);
          if (task.status === 'SUCCESS') return task.result?.suggestion || task.result;
          if (task.status === 'FAILED') throw new ApiError(task.error || 'Suggestion unavailable. Continue writing manually.');
        }
        throw new ApiError('Suggestion timed out. Continue writing manually.');
      }
      if (typeof data.suggestion !== 'string') throw new ApiError('No suggestion was returned.');
      return data.suggestion;
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  submitAIFeedback: async (feedbackPayload) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/ai/feedback`, {
        method: 'POST',
        headers,
        body: JSON.stringify(feedbackPayload)
      });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  getAIFeedback: async (limit = 50) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/ai/feedback?limit=${limit}`, { headers });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  summarizeNotes: async (patientId) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/ai/summarize`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ patientId })
      });
      const data = await checkedJson(response);
      return data.summaries || [];
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  checkMedications: async (newMedications, currentMedications, allergies) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/ai/medication-check`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          new_medications: newMedications,
          current_medications: currentMedications,
          allergies: allergies
        })
      });
      return await checkedJson(response);
    } catch (error) {
      console.error('Medication safety check failed:', error);
      throw error;
    }
  },

  getClinicalAlerts: async (patientData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/ai/alerts`, {
        method: 'POST',
        headers,
        body: JSON.stringify(patientData)
      });
      return await checkedJson(response);
    } catch (error) {
      console.error('Clinical alerts check failed:', error);
      throw error;
    }
  },

  // ADMIN PORTAL
  adminGetUsers: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/admin/users`, { headers });
      const json = await checkedJson(response);
      return json.data || json;
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  adminGetAuditLogs: async (filters = {}) => {
    try {
      const headers = await getAuthHeaders();
      let url = `${BASE_URL}/admin/audit-logs?limit=${filters.limit || 50}`;
      if (filters.userId) url += `&userId=${filters.userId}`;
      if (filters.action) url += `&action=${filters.action}`;

      const response = await requestJson(url, { headers });
      const json = await checkedJson(response);
      return json.data || json;
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  getDoctors: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/doctors/`, { headers });
      const json = await checkedJson(response);
      return json.data || json;
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  getDoctorAvailability: async (doctorId, date) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/doctors/availability/${doctorId}?date=${date}`, { headers });
      const json = await checkedJson(response);
      return json.slots || [];
    } catch (error) {
      console.error(error);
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
      console.error(error);
      throw error;
    }
  },

  adminUpdateUser: async (uid, updates) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/admin/users/${uid}`, {
        method: 'PATCH',
        headers,
        body: JSON.stringify(updates)
      });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },



  // CDS HOOKS CARDS
  getCDSHookCards: async (patientId) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/cds-services/patient-view`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ patientId })
      });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  // TASK STATUS
  getTaskStatus: async (taskId) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/tasks/${taskId}`, { headers });
      return await checkedJson(response);
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  viewDocument: async (url) => {
    try {
      const headers = await getAuthHeaders();
      const fullUrl = url.startsWith('http') ? url : (url.startsWith('/api') ? BASE_URL.replace('/api/v1', '') + url : BASE_URL + url);
      const response = await requestJson(fullUrl, { headers });
      if (!response.ok) await checkedJson(response);
      const blob = await consumeResponse(response, () => response.blob());
      const blobUrl = URL.createObjectURL(blob);
      window.open(blobUrl, '_blank');
      setTimeout(() => URL.revokeObjectURL(blobUrl), 60000);
    } catch (error) {
      console.error('Failed to securely view document:', error);
      alert('Failed to open document: ' + error.message);
    }
  }
};

const latestCalls = new Map();
for (const [operation, action] of Object.entries(FrontendAPI)) {
  FrontendAPI[operation] = async (...args) => {
    const call = (latestCalls.get(operation) || 0) + 1;
    latestCalls.set(operation, call);
    try {
      const result = await action(...args);
      return result;
    } catch (cause) {
      const error = cause instanceof ApiError || cause.status ? cause : new ApiError(cause.message || 'Connection unavailable. Please retry.');
      if (latestCalls.get(operation) === call) window.dispatchEvent(new CustomEvent('api-failed', { detail: { operation, error } }));
      throw error;
    }
  };
}

import { auth } from '../lib/firebase';

const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:5000/api/v1';

const getAuthHeaders = async () => {
  if (!auth.currentUser) {
    await new Promise(resolve => setTimeout(resolve, 500));
  }
  if (!auth.currentUser) return {};
  const token = await auth.currentUser.getIdToken();
  return {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${token}`
  };
};

export const FrontendAPI = {
  getPatients: async (params = {}) => {
    try {
      const headers = await getAuthHeaders();
      let url = `${BASE_URL}/patients/`;
      if (params && Object.keys(params).length > 0) {
        const query = new URLSearchParams();
        if (params.search) query.append('search', params.search);
        if (params.status && params.status !== 'All') query.append('status', params.status);
        if (params.pageSize) query.append('pageSize', params.pageSize);
        if (params.startAfter) query.append('startAfter', params.startAfter);
        if (params.paginate) query.append('paginate', 'true');
        const qs = query.toString();
        if (qs) url += `?${qs}`;
      }
      const response = await fetch(url, { headers });
      if (!response.ok) throw new Error('Failed to fetch patients');
      return await response.json();
    } catch (error) {
      console.error(error);
      return [];
    }
  },

  getPatient: async (patientId) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/patients/${patientId}`, { headers });
      if (!response.ok) throw new Error('Failed to fetch patient');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  createPatient: async (patientData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/patients/`, {
        method: 'POST',
        headers,
        body: JSON.stringify(patientData)
      });
      if (!response.ok) throw new Error('Failed to create patient');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  updatePatient: async (patientId, patientData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/patients/${patientId}`, {
        method: 'PUT',
        headers,
        body: JSON.stringify(patientData)
      });
      if (!response.ok) throw new Error('Failed to update patient');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  getAppointments: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/appointments/`, { headers });
      if (!response.ok) throw new Error('Failed to fetch appointments');
      return await response.json();
    } catch (error) {
      console.error(error);
      return [];
    }
  },
  
  createAppointment: async (appointmentData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/appointments/`, {
        method: 'POST',
        headers,
        body: JSON.stringify(appointmentData)
      });
      if (!response.ok) throw new Error('Failed to create appointment');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  updateAppointment: async (appointmentId, updateData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/appointments/${appointmentId}`, {
        method: 'PUT',
        headers,
        body: JSON.stringify(updateData)
      });
      if (!response.ok) throw new Error('Failed to update appointment');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  deleteAppointment: async (appointmentId) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/appointments/${appointmentId}`, {
        method: 'DELETE',
        headers
      });
      if (!response.ok) throw new Error('Failed to delete appointment');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },
  
  getRequests: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/requests/`, { headers });
      if (!response.ok) throw new Error('Failed to fetch requests');
      return await response.json();
    } catch (error) {
      console.error(error);
      return [];
    }
  },
  
  getSecretaries: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/doctors/secretaries`, { headers });
      if (!response.ok) throw new Error('Failed to fetch secretaries');
      const data = await response.json();
      return data.data;
    } catch (error) {
      console.error(error);
      return [];
    }
  },

  createSecretary: async (secretaryData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/doctors/create-secretary`, {
        method: 'POST',
        headers,
        body: JSON.stringify(secretaryData)
      });
      if (!response.ok) throw new Error('Failed to create secretary account');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  createRequest: async (requestData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/requests/`, {
        method: 'POST',
        headers,
        body: JSON.stringify(requestData)
      });
      if (!response.ok) throw new Error('Failed to create request');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  updateRequest: async (requestId, updateData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/requests/${requestId}`, {
        method: 'PUT',
        headers,
        body: JSON.stringify(updateData)
      });
      if (!response.ok) throw new Error('Failed to update request');
      return await response.json();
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
      const response = await fetch(`${BASE_URL}/upload/`, {
        method: 'POST',
        headers: {
          'Authorization': headers.Authorization
        },
        body: formData
      });
      if (!response.ok) {
        const errData = await response.json().catch(() => ({}));
        throw new Error(errData.message || 'Failed to upload file');
      }
      return await response.json();
    } catch (error) {
      console.error('File upload error:', error);
      throw error;
    }
  },
  
  getConsultations: async (patientId) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/consultations/${patientId}`, { headers });
      if (!response.ok) throw new Error('Failed to fetch consultations');
      return await response.json();
    } catch (error) {
      console.error(error);
      return [];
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
      
      const response = await fetch(url, { headers });
      if (!response.ok) throw new Error('Failed to fetch doctor consultations');
      return await response.json();
    } catch (error) {
      console.error(error);
      return [];
    }
  },

  updateConsultation: async (consultationId, updateData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/consultations/${consultationId}`, {
        method: 'PUT',
        headers,
        body: JSON.stringify(updateData)
      });
      if (!response.ok) throw new Error('Failed to update consultation');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  createConsultation: async (consultationData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/consultations/`, {
        method: 'POST',
        headers,
        body: JSON.stringify(consultationData)
      });
      if (!response.ok) throw new Error('Failed to create consultation');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  finalizeConsultation: async (consultationId) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/consultations/${consultationId}/finalize`, {
        method: 'POST',
        headers
      });
      if (!response.ok) {
        const text = await response.json();
        throw new Error(text.message || 'Failed to finalize consultation');
      }
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  getDashboardData: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/dashboard`, { headers });
      if (!response.ok) throw new Error(`Failed to fetch dashboard data: ${response.status}`);
      const text = await response.text();
      try {
        return JSON.parse(text);
      } catch (e) {
        console.error("Failed to parse dashboard JSON:", text);
        throw e;
      }
    } catch (error) {
      console.error(error);
      return {
        stats: {
          appointments: { value: "0", trend: "up", trendValue: "+0%" },
          consultations: { value: "0", trend: "up", trendValue: "+0%" },
          labResults: { value: "0", trend: "up", trendValue: "+0" },
          activePatients: { value: "0", trend: "up", trendValue: "+0%" }
        },
        chartData: [],
        alerts: []
      };
    }
  },
  
  getLaboratoryResults: async (patientId) => {
    try {
      const headers = await getAuthHeaders();
      const url = patientId ? `${BASE_URL}/laboratory?patientId=${patientId}` : `${BASE_URL}/laboratory`;
      const response = await fetch(url, { headers });
      if (!response.ok) throw new Error('Failed to fetch laboratory results');
      return await response.json();
    } catch (error) {
      console.error(error);
      return [];
    }
  },

  uploadLabResult: async (labData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/laboratory`, {
        method: 'POST',
        headers,
        body: JSON.stringify(labData)
      });
      if (!response.ok) throw new Error('Failed to upload laboratory result');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  updateLaboratoryResult: async (labId, labData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/laboratory/${labId}`, {
        method: 'PUT',
        headers,
        body: JSON.stringify(labData)
      });
      if (!response.ok) throw new Error('Failed to update laboratory result');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  extractLabDocument: async (textOrPayload) => {
    try {
      const headers = await getAuthHeaders();
      const payload = typeof textOrPayload === 'string' ? { text: textOrPayload } : textOrPayload;
      const response = await fetch(`${BASE_URL}/upload/extract-labs`, {
        method: 'POST',
        headers,
        body: JSON.stringify(payload)
      });
      if (!response.ok) throw new Error('Failed to extract lab document');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  getOrders: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/orders`, { headers });
      if (!response.ok) throw new Error('Failed to fetch orders');
      return await response.json();
    } catch (error) {
      console.error(error);
      return [];
    }
  },

  createOrder: async (orderData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/orders`, {
        method: 'POST',
        headers,
        body: JSON.stringify(orderData)
      });
      if (!response.ok) throw new Error('Failed to create order');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  updateOrder: async (orderId, updateData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/orders/${orderId}`, {
        method: 'PUT',
        headers,
        body: JSON.stringify(updateData)
      });
      if (!response.ok) throw new Error('Failed to update order');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  uploadLabOrderResult: async (orderId, file, notes = '') => {
    try {
      const uploadRes = await FrontendAPI.uploadFile(file);
      const updateData = {
        status: 'completed',
        resultUrl: uploadRes.url,
        resultFilename: uploadRes.filename || file.name,
        resultNotes: notes
      };
      return await FrontendAPI.updateOrder(orderId, updateData);
    } catch (error) {
      console.error('Error uploading lab order result:', error);
      throw error;
    }
  },

  getMedications: async (patientId) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/medications/${patientId}`, { headers });
      if (!response.ok) throw new Error('Failed to fetch medications');
      return await response.json();
    } catch (error) {
      console.error(error);
      return [];
    }
  },

  createMedication: async (medData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/medications/`, {
        method: 'POST',
        headers,
        body: JSON.stringify(medData)
      });
      if (!response.ok) throw new Error('Failed to prescribe medication');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  updateMedication: async (medId, updateData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/medications/${medId}`, {
        method: 'PUT',
        headers,
        body: JSON.stringify(updateData)
      });
      if (!response.ok) throw new Error('Failed to update medication');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  getNotifications: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/notifications`, { headers });
      if (!response.ok) throw new Error('Failed to fetch notifications');
      return await response.json();
    } catch (error) {
      console.error(error);
      return [];
    }
  },

  markNotificationRead: async (notificationId) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/notifications/${notificationId}/read`, {
        method: 'PUT',
        headers
      });
      if (!response.ok) throw new Error('Failed to mark notification as read');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  markAllNotificationsRead: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/notifications/read-all`, {
        method: 'PUT',
        headers
      });
      if (!response.ok) throw new Error('Failed to mark all notifications as read');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  getProfile: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/profile`, { 
        headers,
        cache: 'no-store' 
      });
      if (!response.ok) {
        const text = await response.text();
        throw new Error(`Profile fetch failed: ${response.status} ${text}`);
      }
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  updateProfile: async (profileData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/profile`, {
        method: 'POST',
        headers,
        body: JSON.stringify(profileData)
      });
      if (!response.ok) throw new Error('Failed to update profile');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  correlateDiagnostics: async (patientData, historyData, currentData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/ai/correlate`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ patient: patientData, history: historyData, current: currentData })
      });
      if (!response.ok) throw new Error('Failed to correlate diagnostics');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  generateAISuggestion: async (field, patientData, soapData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/ai/suggest`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ field, patient: patientData, soap: soapData })
      });
      if (!response.ok) throw new Error('Failed to generate AI suggestion');
      const data = await response.json();
      return data.suggestion;
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  submitAIFeedback: async (feedbackPayload) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/ai/feedback`, {
        method: 'POST',
        headers,
        body: JSON.stringify(feedbackPayload)
      });
      if (!response.ok) throw new Error('Failed to submit AI feedback');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  getAIFeedback: async (limit = 50) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/ai/feedback?limit=${limit}`, { headers });
      if (!response.ok) throw new Error('Failed to fetch AI feedback');
      return await response.json();
    } catch (error) {
      console.error(error);
      return { feedback: [], count: 0 };
    }
  },

  summarizeNotes: async (patientId) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/ai/summarize`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ patientId })
      });
      if (!response.ok) throw new Error('Failed to summarize notes');
      const data = await response.json();
      return data.summaries || [];
    } catch (error) {
      console.error(error);
      return [];
    }
  },

  checkMedications: async (newMedications, currentMedications, allergies) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/ai/medication-check`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          new_medications: newMedications,
          current_medications: currentMedications,
          allergies: allergies
        })
      });
      if (!response.ok) throw new Error('Failed to check medications');
      return await response.json();
    } catch (error) {
      console.error(error);
      return { conflicts: [], is_safe: true };
    }
  },

  getClinicalAlerts: async (patientData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/ai/alerts`, {
        method: 'POST',
        headers,
        body: JSON.stringify(patientData)
      });
      if (!response.ok) throw new Error('Failed to get clinical alerts');
      return await response.json();
    } catch (error) {
      console.error(error);
      return { alerts: [] };
    }
  },
  
  // ADMIN PORTAL
  adminGetUsers: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/admin/users`, { headers });
      if (!response.ok) throw new Error('Failed to fetch users');
      const json = await response.json();
      return json.data || json;
    } catch (error) {
      console.error(error);
      return [];
    }
  },

  adminGetAuditLogs: async (filters = {}) => {
    try {
      const headers = await getAuthHeaders();
      let url = `${BASE_URL}/admin/audit-logs?limit=${filters.limit || 50}`;
      if (filters.userId) url += `&userId=${filters.userId}`;
      if (filters.action) url += `&action=${filters.action}`;
      
      const response = await fetch(url, { headers });
      if (!response.ok) throw new Error('Failed to fetch audit logs');
      const json = await response.json();
      return json.data || json;
    } catch (error) {
      console.error(error);
      return [];
    }
  },

  getDoctors: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/doctors/`, { headers });
      if (!response.ok) throw new Error('Failed to fetch doctors');
      const json = await response.json();
      return json.data || json;
    } catch (error) {
      console.error(error);
      return [];
    }
  },

  getDoctorAvailability: async (doctorId, date) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/doctors/availability/${doctorId}?date=${date}`, { headers });
      if (!response.ok) throw new Error('Failed to fetch doctor availability');
      const json = await response.json();
      return json.slots || [];
    } catch (error) {
      console.error(error);
      return [];
    }
  },

  adminCreateUser: async (userData) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/admin/users`, {
        method: 'POST',
        headers,
        body: JSON.stringify(userData)
      });
      if (!response.ok) {
        const errorJson = await response.json().catch(() => ({}));
        throw new Error(errorJson.message || 'Failed to create user');
      }
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  adminUpdateUser: async (uid, updates) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/admin/users/${uid}`, {
        method: 'PATCH',
        headers,
        body: JSON.stringify(updates)
      });
      if (!response.ok) throw new Error('Failed to update user');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },



  // CDS HOOKS CARDS
  getCDSHookCards: async (patientId) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/cds-services/patient-view`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ patientId })
      });
      if (!response.ok) throw new Error('Failed to fetch CDS Hook cards');
      return await response.json();
    } catch (error) {
      console.error(error);
      return { cards: [] };
    }
  },

  // TASK STATUS
  getTaskStatus: async (taskId) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/tasks/${taskId}`, { headers });
      if (!response.ok) throw new Error('Failed to fetch task status');
      return await response.json();
    } catch (error) {
      console.error(error);
      throw error;
    }
  },

  getFileUrl: (url) => {
    if (!url) return '';
    if (url.startsWith('http://') || url.startsWith('https://')) return url;
    return url.startsWith('/api') ? BASE_URL.replace('/api/v1', '') + url : (BASE_URL.endsWith('/') ? BASE_URL + url : `${BASE_URL}/${url}`);
  },

  viewDocument: async (url) => {
    try {
      if (!url) return;
      const fullUrl = FrontendAPI.getFileUrl(url);
      window.open(fullUrl, '_blank');
    } catch (error) {
      console.error(error);
      alert('Failed to open document: ' + error.message);
    }
  },

  downloadDocument: async (url, defaultFilename = 'lab_document') => {
    try {
      if (!url) return;
      const fullUrl = FrontendAPI.getFileUrl(url);
      const res = await fetch(fullUrl);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const blob = await res.blob();
      const blobUrl = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = blobUrl;
      const cleanFilename = (defaultFilename || url.split('/').pop() || 'lab_document').split('?')[0];
      a.download = cleanFilename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => window.URL.revokeObjectURL(blobUrl), 1000);
    } catch (err) {
      console.error('Download error:', err);
      window.open(FrontendAPI.getFileUrl(url), '_blank');
    }
  }
};

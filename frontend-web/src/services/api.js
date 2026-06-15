import { auth } from '../lib/firebase';

const BASE_URL = 'http://localhost:5000/api';

const getAuthHeaders = async () => {
  if (!auth.currentUser) return {};
  const token = await auth.currentUser.getIdToken();
  return {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${token}`
  };
};

export const FrontendAPI = {
  getPatients: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/patients/`, { headers });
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

  getDashboardData: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/dashboard`, { headers });
      if (!response.ok) throw new Error('Failed to fetch dashboard data');
      return await response.json();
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
  
  getLaboratoryResults: async () => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/laboratory`, { headers });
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

  correlateDiagnostics: async (patient, history, current) => {
    try {
      const headers = await getAuthHeaders();
      const response = await fetch(`${BASE_URL}/ai/correlate`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ patient, history, current })
      });
      if (!response.ok) throw new Error('Failed to correlate diagnostics');
      return await response.json();
    } catch (error) {
      console.error(error);
      return { correlations: [] };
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
  }
};

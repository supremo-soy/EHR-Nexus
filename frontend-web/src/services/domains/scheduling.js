import {readCompleteList} from '../worklistPages';
import {reportClientFailure} from '../clientDiagnostics';
// scheduling endpoints. Transport, session identity and response checks are shared.
import {BASE_URL,getAuthHeaders,requestJson,checkedJson,ApiError} from '../transport';
export const schedulingAPI = {
  visitIntake: async (id, data) => (await checkedJson(await requestJson(`${BASE_URL}/appointments/${encodeURIComponent(id)}/intake`, {
    method: data ? 'PUT' : 'GET', headers: await getAuthHeaders(), ...(data ? {body:JSON.stringify(data)} : {})
  }))).data,
  getAppointments: async () => {
    try {
      const headers = await getAuthHeaders();
      return await readCompleteList('appointments/', {}, headers);
    } catch (error) {
      reportClientFailure('scheduling',error);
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
      reportClientFailure('scheduling',error);
      throw error;
    }
  },
  // Whether a secretary handles this doctor's appointments (solo doctors cancel visits themselves).
  getFrontDesk: async () => { const data = await checkedJson(await requestJson(`${BASE_URL}/appointments/front-desk`, { headers: await getAuthHeaders() })); return { any: data.available === true, clinics: Array.isArray(data.clinics) ? data.clinics : [] }; },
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
      reportClientFailure('scheduling',error);
      throw error;
    }
  },
  deleteAppointment: async (appointmentId, expectedRevision) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/appointments/${appointmentId}`, {
        method: 'DELETE',
        headers, body: JSON.stringify({expectedRevision})
      });
      return await checkedJson(response);
    } catch (error) {
      reportClientFailure('scheduling',error);
      throw error;
    }
  },
  getDoctorSchedules: async (clinic) => {
    try {
      const headers = await getAuthHeaders();
      const json = await checkedJson(await requestJson(`${BASE_URL}/doctors/schedules${clinic ? '?' + new URLSearchParams({ clinicName: clinic }) : ''}`, { headers }));
      if (!Array.isArray(json.data?.doctors)) throw new ApiError('Doctor schedules could not be read. Please retry.', 502);
      return json.data;
    } catch (error) {
      reportClientFailure('scheduling',error);
      throw error;
    }
  },
  saveDoctorSchedule: async (doctorId, schedule) => {
    try {
      const headers = await getAuthHeaders();
      const json = await checkedJson(await requestJson(`${BASE_URL}/doctors/schedules/${encodeURIComponent(doctorId)}`, { method: 'PUT', headers, body: JSON.stringify(schedule) }));
      return json.data;
    } catch (error) {
      reportClientFailure('scheduling',error);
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
      reportClientFailure('scheduling',error);
      throw error;
    }
  },
  getDoctorAvailability: async (doctorId, date, options = {}) => {
    try {
      const headers = await getAuthHeaders();
      const params = new URLSearchParams({date});
      if (options.excludeAppointmentId) params.set('excludeAppointmentId', options.excludeAppointmentId);
      if (options.durationMinutes) params.set('durationMinutes', options.durationMinutes);
      if (options.clinicName) params.set('clinicName', options.clinicName);
      const response = await requestJson(`${BASE_URL}/doctors/availability/${encodeURIComponent(doctorId)}?${params}`, { headers });
      const json = await checkedJson(response);
      if (!Array.isArray(json.slots)) throw new ApiError('Available appointment times could not be read. Please retry.',502);
      return json.slots;
    } catch (error) {
      reportClientFailure('scheduling',error);
      throw error;
    }
  }
};

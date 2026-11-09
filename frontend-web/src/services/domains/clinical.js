import {readCompleteList, readPage} from '../worklistPages';
import {reportClientFailure} from '../clientDiagnostics';
// clinical endpoints. Transport, session identity and response checks are shared.
import {BASE_URL,getAuthHeaders,getDraftHeaders,consultationPayload,requestJson,checkedJson,ApiError} from '../transport';
import {FrontendAPI} from '../registry';
export const clinicalAPI = {
  getDoctorConsultationsPage: filters => readPage('consultations/history', {...filters, pageSize: 10}),
  correctDiagnosticFinding: async (taskId, data) => checkedJson(await requestJson(`${BASE_URL}/ai/tasks/${encodeURIComponent(taskId)}/finding-reviews`, {
    method:'POST', headers:await getAuthHeaders(), body:JSON.stringify(data),
  })),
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
  getConsultations: async (patientId) => {
    try {
      const headers = await getAuthHeaders();
      return (await readCompleteList(`consultations/${encodeURIComponent(patientId)}`, {}, headers)).sort((a,b)=>(Date.parse(b.date)||0)-(Date.parse(a.date)||0));
    } catch (error) {
      reportClientFailure('clinical',error);
      throw error;
    }
  },
  getConsultationQueue: async (params = {}) => checkedJson(await requestJson(`${BASE_URL}/consultations/queue?${new URLSearchParams(Object.entries({...params, paging: 'cursor'}).filter(([, value]) => value !== null && value !== undefined))}`,  {
    headers: await getAuthHeaders()
  })),
  getDoctorConsultations: async (startDate, endDate, page = 1, filters = {}) => {
    try {
      const headers = await getAuthHeaders();
      const rows = await readCompleteList('consultations/history', {startDate, endDate, search: filters.search, status: filters.status, pageSize: 50}, headers);
      rows.sort((a,b) => (Date.parse(b.date)||0)-(Date.parse(a.date)||0) || b.id.localeCompare(a.id));
      const selectedPage = Math.min(Math.max(1, page), Math.max(1, Math.ceil(rows.length/10)));
      return {consultations: rows.slice((selectedPage-1)*10, selectedPage*10), total: rows.length, page: selectedPage, pageSize: 10, hasMore: selectedPage*10 < rows.length};
    } catch (error) {
      reportClientFailure('clinical',error);
      throw error;
    }
  },
  getConsultationRecord: async id => checkedJson(await requestJson(`${BASE_URL}/consultations/record/${encodeURIComponent(id)}?signaturePreview=current`, {
    headers: await getAuthHeaders()
  })),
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
      reportClientFailure('clinical',error);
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
      reportClientFailure('clinical',error);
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
  finalizeConsultation: async (consultationId) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/consultations/${consultationId}/finalize`, {
        method: 'POST',
        headers
      });

      return await checkedJson(response);
    } catch (error) {
      reportClientFailure('clinical',error);
      throw error;
    }
  },
  getDashboardData: async () => checkedJson(await requestJson(`${BASE_URL}/dashboard`, { headers: await getAuthHeaders() })),
  getMedications: async (patientId) => {
    try {
      const headers = await getAuthHeaders();
      return (await readCompleteList(`medications/${encodeURIComponent(patientId)}`, {}, headers)).sort((a,b)=>(Date.parse(b.created_at)||0)-(Date.parse(a.created_at)||0));
    } catch (error) {
      reportClientFailure('clinical',error);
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
      reportClientFailure('clinical',error);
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
      reportClientFailure('clinical',error);
      throw error;
    }
  },
  correlateDiagnostics: async (patientData, historyData, currentData, analysisRequestId) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/ai/correlate`, {
        method: 'POST',
        headers,
          body: JSON.stringify({ patient: patientData, history: historyData, current: currentData, analysisRequestId })
      });
      return await checkedJson(response);
    } catch (error) {
      reportClientFailure('clinical',error);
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
      reportClientFailure('clinical',error);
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
      reportClientFailure('clinical',error);
      throw error;
    }
  },
  getAIFeedback: async (limit = 50) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/ai/feedback?limit=${limit}`, { headers });
      return await checkedJson(response);
    } catch (error) {
      reportClientFailure('clinical',error);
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
      reportClientFailure('clinical',error);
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
      reportClientFailure('clinical',error);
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
      reportClientFailure('clinical',error);
      throw error;
    }
  },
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
      reportClientFailure('clinical',error);
      throw error;
    }
  },
  getTaskStatus: async (taskId) => {
    try {
      const headers = await getAuthHeaders();
      const response = await requestJson(`${BASE_URL}/tasks/${taskId}`, { headers });
      return await checkedJson(response);
    } catch (error) {
      reportClientFailure('clinical',error);
      throw error;
    }
  }
};

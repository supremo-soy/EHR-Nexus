import {readCompleteList, readPage} from '../worklistPages';
import {reportClientFailure} from '../clientDiagnostics';
// documents endpoints. Transport, session identity and response checks are shared.
import {BASE_URL,getAuthHeaders,consumeResponse,requestJson,pendingRequestQueues,checkedJson,ApiError,auth} from '../transport';
import {FrontendAPI} from '../registry';

// Waits for the security scan of one upload; only a cleared file is returned.
async function untilScanned(upload, owner) {
  if (!upload.scanState) throw new ApiError('Upload security status could not be confirmed. Refresh your upload security list.',423);
  for(let attempt=0;attempt<60;attempt++){
    if(auth.currentUser!==owner)throw new ApiError('Account changed. Reopen your documents after signing in.',401);
    if(upload.scanState==='clean')return upload;
    if(['scan-failed','rejected','unscanned'].includes(upload.scanState)){
      const error=new ApiError(upload.message||'File remains quarantined. Retry the security scan before attaching it.',423);
      error.upload=upload;throw error;
    }
    await new Promise(resolve=>setTimeout(resolve,2000));
    const status=await checkedJson(await requestJson(`${BASE_URL}/upload/${encodeURIComponent(upload.filename)}/scan`,{headers:await getAuthHeaders()}));
    Object.assign(upload,status);
  }
  const error=new ApiError('File remains quarantined. Reopen upload security status before retrying; do not upload a duplicate.',423);error.upload=upload;throw error;
}

export const documentsAPI = {
  getRequestsPage: filters => readPage('requests/', filters),
  getRequests: async () => {
    try {
      const owner = auth.currentUser;
      const headers = await getAuthHeaders();
      if (owner && auth.currentUser !== owner) throw new ApiError('Account changed. Reload records after signing in.', 401);
      const key = headers.Authorization;
      let pending = pendingRequestQueues.get(key);
      if (!pending) {
        pending = (async () => {
          try { return (await readCompleteList('requests/', {}, headers)).sort((a,b)=>String(b.created_at||b.date||'').localeCompare(String(a.created_at||a.date||'')) || b.id.localeCompare(a.id)); }
          finally { if (pendingRequestQueues.get(key) === pending) pendingRequestQueues.delete(key); }
        })();
        pendingRequestQueues.set(key, pending);
      }
      const result = await pending;
      if (owner && auth.currentUser !== owner) throw new ApiError('Account changed. Reload records after signing in.', 401);
      return result;
    } catch (error) {
      reportClientFailure('documents',error);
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
      reportClientFailure('documents',error);
      throw error;
    }
  },
  getRequestSourceOptions: async (type, patientId) => {
    const query = new URLSearchParams({ type, ...(patientId ? { patientId } : {}) });
    return checkedJson(await requestJson(`${BASE_URL}/requests/source-options?${query}`, { headers: await getAuthHeaders() }));
  },
  getRequestSources: async id => checkedJson(await requestJson(`${BASE_URL}/requests/${encodeURIComponent(id)}/sources`, { headers: await getAuthHeaders() })),
  generateRequestDraft: async (id, data) => checkedJson(await requestJson(`${BASE_URL}/requests/${encodeURIComponent(id)}/draft`, { method: 'POST', headers: await getAuthHeaders(), body: JSON.stringify(data) })),
  previewRequestDraft: async (id, data) => checkedJson(await requestJson(`${BASE_URL}/requests/${encodeURIComponent(id)}/preview-draft`, { method: 'POST', headers: await getAuthHeaders(), body: JSON.stringify(data) })),
  finalizeRequestDraft: async (id, data) => checkedJson(await requestJson(`${BASE_URL}/requests/${encodeURIComponent(id)}/finalize-draft`, { method: 'POST', headers: await getAuthHeaders(), body: JSON.stringify(data) })),
  requestAction: async (id, data) => checkedJson(await requestJson(`${BASE_URL}/requests/${encodeURIComponent(id)}/actions`, { method: 'POST', headers: await getAuthHeaders(), body: JSON.stringify(data) })),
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
      reportClientFailure('documents',error);
      throw error;
    }
  },
  uploadFile: async (file) => {
    let pendingUpload=null;
    try {
      const owner=auth.currentUser;
      const headers = await getAuthHeaders();
      const formData = new FormData();
      formData.append('file', file);
      // Keep the authenticated session and transport owner binding. The browser
      // supplies the multipart boundary; only the JSON content type is removed.
      delete headers['Content-Type'];
      const response = await requestJson(`${BASE_URL}/upload/`, {
        method: 'POST',
        headers,
        body: formData
      });

      const upload=await checkedJson(response);
      pendingUpload=upload;
      return await untilScanned(upload,owner);
    } catch (error) {
      if(pendingUpload&&error.status!==401)error.upload=pendingUpload;
      throw error;
    }
  },
  // Joins the caller's own uploaded pages, in order, into one PDF report.
  joinUploadedPages: async filenames => {
    const owner=auth.currentUser;
    const upload=await checkedJson(await requestJson(`${BASE_URL}/upload/pages`,{method:'POST',headers:await getAuthHeaders(),body:JSON.stringify({filenames})}));
    try{return await untilScanned(upload,owner);}
    catch(error){if(error.status!==401)error.upload=upload;throw error;}
  },
  getUploadScan:async filename=>checkedJson(await requestJson(`${BASE_URL}/upload/${encodeURIComponent(filename)}/scan`,{headers:await getAuthHeaders()})),
  getUploadPreview: async filename => {
    // The upload endpoint rechecks ownership and clean-byte clearance on every read.
    const response = await requestJson(`${BASE_URL}/upload/${encodeURIComponent(filename)}`, {headers:await getAuthHeaders()});
    if (!response.ok) await checkedJson(response);
    const blob = await consumeResponse(response, () => response.blob());
    if (!['application/pdf','image/png','image/jpeg','image/webp','image/bmp'].includes(blob.type)) throw new ApiError('This file type cannot be previewed safely.',415);
    return blob;
  },
  getUploadSecurity:async()=>checkedJson(await requestJson(`${BASE_URL}/upload/security`,{headers:await getAuthHeaders()})),
  retryUploadScan:async filename=>checkedJson(await requestJson(`${BASE_URL}/upload/${encodeURIComponent(filename)}/scan`,{method:'POST',headers:await getAuthHeaders(),body:'{}'})),
  generateOrderDocument: async orderId => checkedJson(await requestJson(`${BASE_URL}/orders/${orderId}/document`, {
    method: 'POST', headers: await getAuthHeaders()
  })),
  getLabResult: async id => checkedJson(await requestJson(`${BASE_URL}/laboratory/${encodeURIComponent(id)}`, {
    headers: await getAuthHeaders()
  })),
  reviewLabResult: async (id, data) => checkedJson(await requestJson(`${BASE_URL}/laboratory/${encodeURIComponent(id)}/review`, {
    method: 'POST', headers: await getAuthHeaders(), body: JSON.stringify(data)
  })),
  shareLabWithPatient: async (id, data) => checkedJson(await requestJson(`${BASE_URL}/laboratory/${encodeURIComponent(id)}/share-with-patient`, {
    method: 'POST', headers: await getAuthHeaders(), body: JSON.stringify(data)
  })),
  correctLabResult: async (id, data) => checkedJson(await requestJson(`${BASE_URL}/laboratory/${encodeURIComponent(id)}/corrections`, {
    method: 'POST', headers: await getAuthHeaders(), body: JSON.stringify(data)
  })),
  submitPatientDocument: async data => checkedJson(await requestJson(`${BASE_URL}/laboratory/submissions`, {
    method: 'POST', headers: await getAuthHeaders(), body: JSON.stringify(data)
  })),
  reviewLabDocument: async (id, data) => checkedJson(await requestJson(`${BASE_URL}/laboratory/${encodeURIComponent(id)}/document-review`, {
    method: 'POST', headers: await getAuthHeaders(), body: JSON.stringify(data)
  })),
  checkDocumentIntake: async (id, data) => checkedJson(await requestJson(`${BASE_URL}/laboratory/${encodeURIComponent(id)}/intake`, {
    method: 'POST', headers: await getAuthHeaders(), body: JSON.stringify(data)
  })),
  retryDocumentReading: async (id, data) => checkedJson(await requestJson(`${BASE_URL}/laboratory/${encodeURIComponent(id)}/retry-reading`, {
    method: 'POST', headers: await getAuthHeaders(), body: JSON.stringify(data)
  })),
  getLaboratoryResults: async (patientId) => {
    try {
      const headers = await getAuthHeaders();
      return await readCompleteList('laboratory', {patientId}, headers);
    } catch (error) {
      reportClientFailure('documents',error);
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
      reportClientFailure('documents',error);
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
      reportClientFailure('documents',error);
      throw error;
    }
  },
  getOrders: async () => {
    try {
      const headers = await getAuthHeaders();
      return await readCompleteList('orders', {}, headers);
    } catch (error) {
      reportClientFailure('documents',error);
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
      reportClientFailure('documents',error);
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
      reportClientFailure('documents',error);
      throw error;
    }
  },
  uploadLabOrderResult: async (orderId, file, notes = '') => {
    try {
      const uploadRes = await FrontendAPI.uploadFile(file);
      return FrontendAPI.submitPatientDocument({ orderId, fileUrl: uploadRes.url, filename: uploadRes.filename, notes, documentCategory: 'laboratory' });
    } catch (error) {
      reportClientFailure('documents',error);
      throw error;
    }
  },
  viewDocument: async (url, { inlineError = false, body = null } = {}) => {
    // Reserve the tab during the click, before asynchronous authentication/reads.
    const preview = window.open('about:blank', '_blank');
    if (preview) preview.opener = null;
    try {
      const headers = await getAuthHeaders();
      const fullUrl = url.startsWith('http') ? url : (url.startsWith('/api') ? BASE_URL.replace('/api/v1', '') + url : BASE_URL + url);
      const response = await requestJson(fullUrl, body ? { method: 'POST', headers, body: JSON.stringify(body) } : { headers });
      if (!response.ok) await checkedJson(response);
      const blob = await consumeResponse(response, () => response.blob());
      const blobUrl = URL.createObjectURL(blob);
      if (preview) {
        if (preview.closed) { URL.revokeObjectURL(blobUrl); return; }
        preview.location.replace(blobUrl);
      } else {
        const link = document.createElement('a'); link.href = blobUrl;
        link.download = new URL(fullUrl, window.location.origin).pathname.split('/').pop() || 'document';
        link.click();
      }
      setTimeout(() => URL.revokeObjectURL(blobUrl), 60000);
    } catch (error) {
      if (preview && !preview.closed) preview.close();
      reportClientFailure('documents',error);
      if (inlineError) throw error;
      alert('Failed to open document: ' + error.message);
    }
  }
};

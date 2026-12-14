import { target } from './firebaseTarget';
import { auth } from '../lib/firebase';
import { resolveApiBaseUrl, isNgrokApiRequest } from './apiBaseUrl';
import { browserSessionHeader } from './browserSessions';
import { requestRecentAuthentication } from './recentAuth';

export const BASE_URL = resolveApiBaseUrl(import.meta.env.VITE_API_URL, import.meta.env.DEV);
const headerOwners=new WeakMap();

export const getAuthHeaders = async () => {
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
  const owner = auth.currentUser;
  const token = await owner.getIdToken();
  if (auth.currentUser !== owner) throw new ApiError('Account changed. Reload after signing in.', 401);
  const sessionKey = browserSessionHeader(owner.uid);
  const headers={
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${token}`,
    ...(sessionKey ? { 'X-Web-Session': sessionKey } : {})
  };
  headerOwners.set(headers,owner);
  return headers;
};

export const getDraftHeaders = async (ownerId) => {
  // Bind note content to the identity that created this workspace. A delayed
  // save must not acquire the next account's token during shared-browser use.
  const owner = auth.currentUser;
  if (!ownerId || owner?.uid !== ownerId) throw new ApiError('Draft account changed. Sign in again before saving.',401);
  const token = await owner.getIdToken();
  if (auth.currentUser?.uid !== ownerId) throw new ApiError('Draft account changed. Sign in again before saving.',401);
  const sessionKey = browserSessionHeader(owner.uid);
  const headers={ 'Content-Type': 'application/json', Authorization: `Bearer ${token}`, ...(sessionKey ? { 'X-Web-Session': sessionKey } : {}) };
  headerOwners.set(headers,owner);
  return headers;
};

const soapFields = (source = {}) => Object.fromEntries(['subjective', 'objective', 'assessment', 'plan'].map(key => [key, source[key] || '']));
export const consultationPayload = data => ({ ...data, soap: soapFields(data.soap),
  ...(data.soap?.revision !== undefined ? { expectedRevision: data.soap.revision } : {}) });
export class ApiError extends Error {
  constructor(message, status = 0, requestId = '') { super(message); this.name = 'ApiError'; this.status = status; this.requestId=/^[a-f0-9]{32}$/.test(requestId)?requestId:''; }
}
const pendingResponses = new WeakMap();
// Share only simultaneous reads. Completed clinical data is never cached here.
export const pendingRequestQueues = new Map();
const requestTimeout = mutation => new ApiError(mutation
  ? 'The request timed out. Its result is unconfirmed. Reload records before repeating a change.'
  : 'Loading records timed out. Please retry.', 408);
export const consumeResponse = async (response, consume) => {
  const pending = pendingResponses.get(response);
  try { return await consume(); }
  catch (error) {
    if (pending?.controller.signal.aborted) {
      const error=requestTimeout(pending.mutation);
      const identity=response.headers?.get?.('X-Request-ID')||'';
      error.requestId=/^[a-f0-9]{32}$/.test(identity)?identity:'';
      throw error;
    }
    throw error;
  } finally {
    if (pending) clearTimeout(pending.timer);
    pendingResponses.delete(response);
  }
};
export const checkedJson = async response => consumeResponse(response, async () => {
  const headerId=response.headers?.get?.('X-Request-ID')||'';
  let result;
  try { result = typeof response.text === 'function' ? JSON.parse(await response.text()) : await response.json(); }
  catch {
    if (!response.ok) throw new ApiError(response.status === 403 ? 'Access denied.' : 'Service unavailable. Please retry.', response.status,headerId);
    throw new ApiError('The service returned an unreadable response. Please retry.', response.status,headerId);
  }
  if (!response.ok) {
    const supplied=typeof result?.message==='string'?result.message:'';
    const unsafe=/-----BEGIN |(?:sk|pk)_(?:test|live)_|whsk_|Bearer\s|https?:\/\/|[A-Z]:[\\/]|Traceback/i.test(supplied);
    // The daily database limit has its own plain message from the server (services/daily_limit.py).
    const message=result?.code==='DAILY_LIMIT'&&!unsafe&&supplied?supplied:response.status>=500?'Service unavailable. Refresh records before retrying; a submitted change may already have completed.':!unsafe&&supplied.length<=600&&supplied?supplied:'Request failed. Please retry.';
    throw Object.assign(new ApiError(message,response.status,result?.requestId||headerId), { code: result?.code });
  }
  return result;
});

export const requestJson = async (url, options = {}) => {
  // A delayed refusal belongs to the account that transmitted this request.
  const headerOwner=headerOwners.get(options.headers);
  const requestOwner=headerOwner||auth.currentUser;
  const sentSession=options.headers?.get?.('X-Web-Session')||options.headers?.['X-Web-Session']||options.headers?.['x-web-session'];
  if(headerOwner&&auth.currentUser!==headerOwner)throw new ApiError('Account changed. Sign in again.',401);
  const controller = new AbortController();
  const mutation = Boolean(options.method && !['GET', 'HEAD'].includes(options.method.toUpperCase()));
  // A refresh after any workflow change must not join a read started before it.
  if (mutation && url.startsWith(`${BASE_URL}/requests/`)) pendingRequestQueues.clear();
  const timer = setTimeout(() => controller.abort(), options.timeoutMs || (mutation ? 60000 : 20000));
  try {
    let headers = options.headers;
    if (target && url.startsWith(BASE_URL + '/')) {
      headers = new Headers(headers);
      headers.set('X-EHR-Generation', target.generation);
    }
    if (isNgrokApiRequest(url, BASE_URL, window.location.href)) {
      headers = new Headers(headers);
      headers.set('ngrok-skip-browser-warning', '1');
    }
    let response = await fetch(url, { ...options, headers, signal: controller.signal });
    if (target && response.status === 409 && response.headers.get('X-EHR-Changed') === '1') {
      window.location.replace('/');
      throw new ApiError('Workspace changed. Sign in again.', 409);
    }
    if(response.status===401&&requestOwner&&auth.currentUser===requestOwner&&sentSession===browserSessionHeader(requestOwner.uid)&&url!==`${BASE_URL}/account/sessions`){
      window.dispatchEvent(new CustomEvent('ehr-session-expired',{detail:{uid:requestOwner.uid}}));
    }
    if(response.status===428&&!options.reauthenticated&&(await response.clone().json().catch(()=>null))?.code==='RECENT_AUTH_REQUIRED'){
      clearTimeout(timer);
      const owner=requestOwner;
      if(!owner||auth.currentUser!==owner)throw new ApiError('Account changed. Sign in again.',401);
      try{await requestRecentAuthentication();}catch(cause){throw new ApiError(cause.message,428);}
      if(!owner||auth.currentUser!==owner)throw new ApiError('Account changed. Sign in again.',401);
      const token=await owner.getIdToken(true);
      if(auth.currentUser!==owner)throw new ApiError('Account changed. Sign in again.',401);
      const key=browserSessionHeader(owner.uid);
      if(key){
        await checkedJson(await requestJson(`${BASE_URL}/account/sessions`,{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({sessionKey:key})}));
        if(auth.currentUser!==owner)throw new ApiError('Account changed. Sign in again.',401);
      }
      // The server rejected this request before mutation. Retry only this explicit
      // precondition failure, never a timeout, failed payment, or lost response.
      return requestJson(url,{...options,headers:{...options.headers,Authorization:`Bearer ${token}`},reauthenticated:true});
    }
    // Fetch resolves at headers; keep the deadline active until the body is read.
    pendingResponses.set(response, { controller, timer, mutation });
    return response;
  }
  catch (error) {
    clearTimeout(timer);
    if (controller.signal.aborted) throw requestTimeout(mutation);
    if (error instanceof TypeError) {
      throw new ApiError('Cannot connect to the backend API. Check that the EHR Nexus Backend is running and your connection is available. Then retry.');
    }
    throw error;
  }
};


export {auth,browserSessionHeader};

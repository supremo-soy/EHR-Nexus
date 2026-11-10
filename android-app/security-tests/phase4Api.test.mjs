import { beforeEach, expect, test, vi } from 'vitest';
const mocks = vi.hoisted(() => ({ auth: { currentUser: { uid: 'doctor-a', getIdToken: async () => 'synthetic' }, authStateReady: async () => {} } }));
vi.mock('../frontend-web/src/lib/firebase', () => ({ auth: mocks.auth }));
import { FrontendAPI, checkedJson } from '../frontend-web/src/services/api.js';
import { resolveApiBaseUrl } from '../frontend-web/src/services/apiBaseUrl.js';
beforeEach(() => { vi.stubGlobal('fetch', vi.fn()); });

test('rescheduling availability encodes the original booking and selected duration', async () => {
  fetch.mockResolvedValue({ok:true,status:200,json:async()=>({slots:['9:00 AM']})});
  await expect(FrontendAPI.getDoctorAvailability('doctor-a', '2026-10-15', {excludeAppointmentId:'synthetic & booking',durationMinutes:60})).resolves.toEqual(['9:00 AM']);
  const url=new URL(fetch.mock.lastCall[0], 'http://synthetic.test');
  expect(url.searchParams.get('excludeAppointmentId')).toBe('synthetic & booking');
  expect(url.searchParams.get('durationMinutes')).toBe('60');
  fetch.mockResolvedValue({ok:true,status:200,json:async()=>({})});
  await expect(FrontendAPI.getDoctorAvailability('doctor-a', '2026-10-15')).rejects.toThrow('could not be read');
});

test('local development login uses the same-origin API proxy', async () => {
  for (const value of [undefined, '/api/v1', 'http://localhost:5000/api/v1', 'http://127.0.0.1:5000/api/v1/']) {
    expect(resolveApiBaseUrl(value, true)).toBe('/api/v1');
  }
  expect(resolveApiBaseUrl('https://api.example.test/api/v1', true)).toBe('https://api.example.test/api/v1');
  expect(resolveApiBaseUrl('http://localhost:5000/api/v1', false)).toBe('http://localhost:5000/api/v1');
  fetch.mockResolvedValue({ ok:true, status:200, json:async()=>({role:'Doctor'}) });
  await expect(FrontendAPI.getProfile()).resolves.toEqual({role:'Doctor'});
  expect(fetch.mock.lastCall[0]).toBe('/api/v1/profile');
  expect(fetch.mock.lastCall[1].headers.Authorization).toBe('Bearer synthetic');
});

test('consultation worklist and history filters use authenticated encoded requests', async () => {
  fetch.mockResolvedValue({ok:true,status:200,json:async()=>({})});
  await FrontendAPI.getConsultationQueue();
  expect(fetch.mock.lastCall[0]).toContain('/consultations/queue');
  expect(fetch.mock.lastCall[1].headers.Authorization).toBe('Bearer synthetic');
  fetch.mockResolvedValue({ok:true,status:200,json:async()=>({items:[],hasMore:false,nextCursor:null})});
  await FrontendAPI.getDoctorConsultations('', '', 1, {search:'Synthetic & test',status:'finalized'});
  const url=new URL(fetch.mock.lastCall[0], 'http://synthetic.test');
  expect(url.searchParams.get('search')).toBe('Synthetic & test');
  expect(url.searchParams.get('status')).toBe('finalized');
});
test('HTTP errors retain status and message; reads never turn into empty arrays', async () => {
  fetch.mockResolvedValue({ ok: false, status: 403, text: async () => JSON.stringify({ message: 'Synthetic access denial' }) });
  await expect(FrontendAPI.getPatients()).rejects.toMatchObject({ status: 403, message: 'Synthetic access denial' });
  await expect(FrontendAPI.getOrders()).rejects.toMatchObject({ status: 403 });
});

test('history sorts all server batches newest first before selecting display pages', async () => {
  const older = Array.from({length:10},(_,i)=>({id:'old-'+i,date:`2026-06-${String(i+1).padStart(2,'0')}`}));
  const newest = {id:'new',date:'2026-11-06T09:00:00+08:00'};
  const sameDayLater = {id:'later',date:'2026-11-06T15:00:00+08:00'};
  const unknown = {id:'undated',date:null};
  const responses = () => {
    fetch.mockImplementationOnce(async url => {
      expect(new URL(url,'http://synthetic.test').searchParams.get('pageSize')).toBe('50');
      return {ok:true,status:200,json:async()=>({items:older,hasMore:true,nextCursor:'next-batch'})};
    }).mockImplementationOnce(async url => {
      expect(new URL(url,'http://synthetic.test').searchParams.get('pageSize')).toBe('50');
      return {ok:true,status:200,json:async()=>({items:[unknown,newest,sameDayLater],hasMore:false,nextCursor:null})};
    });
  };
  responses();
  const first = await FrontendAPI.getDoctorConsultations('','',1);
  expect(first.consultations.slice(0,2).map(row=>row.id)).toEqual(['later','new']);
  expect(first.total).toBe(13); expect(first.hasMore).toBe(true);
  expect(new URL(fetch.mock.lastCall[0],'http://synthetic.test').searchParams.get('cursor')).toBe('next-batch');
  responses();
  const second = await FrontendAPI.getDoctorConsultations('','',2);
  expect(second.consultations.map(row=>row.id)).toEqual(['old-1','old-0','undated']);
  expect(second.hasMore).toBe(false);
});
test('HTML outage and malformed successful response have recoverable errors', async () => {
  await expect(checkedJson({ ok: false, status: 503, text: async () => '<html>outage</html>' })).rejects.toMatchObject({ status: 503 });
  await expect(checkedJson({ ok: true, status: 200, text: async () => 'bad-json' })).rejects.toThrow('unreadable');
});
test('dashboard network failure rejects instead of returning invented zeros', async () => {
  fetch.mockRejectedValue(new TypeError('Synthetic offline'));
  await expect(FrontendAPI.getDashboardData()).rejects.toMatchObject({ status: 0 });
});

test('diagnostic network failure explains the connection problem without repeating submission', async () => {
  fetch.mockRejectedValue(new TypeError('Failed to fetch'));
  await expect(FrontendAPI.correlateDiagnostics({ id: 'synthetic-patient' }, [], { subjective: 'Synthetic fever' }))
    .rejects.toMatchObject({ status: 0, message: expect.stringContaining('Cannot connect to the backend API') });
  expect(fetch).toHaveBeenCalledOnce();
});
test('draft envelope and revisions survive client save and clear', async () => {
  fetch.mockResolvedValue({ ok: true, status: 200, json: async () => ({ draft: null, revision: 3 }) });
  expect(await FrontendAPI.getClinicalDraft('p', 'doctor-a')).toEqual({ draft: null, revision: 3 });
  await FrontendAPI.saveClinicalDraft('p', { subjective: 'Synthetic' }, 'doctor-a', 3);
  expect(JSON.parse(fetch.mock.lastCall[1].body).expectedRevision).toBe(3);
  await FrontendAPI.deleteClinicalDraft('p', 'doctor-a', 4);
  expect(fetch.mock.lastCall[0]).toContain('expectedRevision=4');
});

test('read timeout is visible and never returns successful empty data', async () => {
  vi.useFakeTimers();
  try {
    fetch.mockImplementation((url, options) => new Promise((resolve, reject) => options.signal.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')))));
    const result = FrontendAPI.getPatients().catch(error => error);
    await vi.advanceTimersByTimeAsync(20001);
    expect(await result).toMatchObject({ status: 408, message: 'Loading records timed out. Please retry.' });
  } finally { vi.useRealTimers(); }
});

test('an older failed read cannot replace a newer successful dataset with an error', async () => {
  let failOld;
  const failed = vi.fn(); window.addEventListener('api-failed', failed);
  try {
    fetch.mockImplementationOnce(() => new Promise((resolve, reject) => { failOld = reject; }))
      .mockResolvedValueOnce({ ok: true, status: 200, json: async () => [] });
    const old = FrontendAPI.getPatients().catch(error => error);
    await Promise.resolve(); await Promise.resolve();
    expect(await FrontendAPI.getPatients()).toEqual([]);
    failOld(new Error('Old request failed')); await old;
    expect(failed).not.toHaveBeenCalled();
  } finally { window.removeEventListener('api-failed', failed); }
});

test('a response body stalled after headers still times out', async () => {
  vi.useFakeTimers();
  try {
    fetch.mockImplementation(async (url, options) => ({
      ok: true, status: 200,
      text: () => new Promise((resolve, reject) => options.signal.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError'))))
    }));
    const result = FrontendAPI.getPatients().catch(error => error);
    await vi.advanceTimersByTimeAsync(20001);
    expect(await result).toMatchObject({ status: 408, message: 'Loading records timed out. Please retry.' });
  } finally { vi.useRealTimers(); }
});

test('mutation timeout still warns that the change may have completed', async () => {
  vi.useFakeTimers();
  try {
    fetch.mockImplementation((url, options) => new Promise((resolve, reject) => options.signal.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')))));
    const result = FrontendAPI.updateConsultation('synthetic', { soap: {}, expectedRevision: 1 }).catch(error => error);
    await vi.advanceTimersByTimeAsync(60001);
    expect(await result).toMatchObject({ status: 408, message: expect.stringContaining('Its result is unconfirmed') });
    expect(fetch).toHaveBeenCalledOnce();
  } finally { vi.useRealTimers(); }
});

test('history list and individual record API use separate authenticated reads', async () => {
  fetch.mockResolvedValue({ ok: true, status: 200, json: async () => ({ items: [], hasMore: false, nextCursor: null }) });
  await FrontendAPI.getDoctorConsultations('2026-10-01', '2026-10-12', 2);
  const url = new URL(fetch.mock.lastCall[0], 'http://synthetic.test');
  expect(url.searchParams.get('paging')).toBe('cursor');
  expect(url.searchParams.get('startDate')).toBe('2026-10-01');
  await FrontendAPI.getConsultationRecord('synthetic id');
  expect(fetch.mock.lastCall[0]).toContain('/consultations/record/synthetic%20id');
  expect(fetch.mock.lastCall[1].headers.Authorization).toBe('Bearer synthetic');
});

test('simultaneous queue loads share one read but a later refresh fetches fresh data', async () => {
  let finish;
  fetch.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }));
  const first = FrontendAPI.getRequests();
  const second = FrontendAPI.getRequests();
  await vi.waitFor(() => expect(fetch).toHaveBeenCalledOnce());
  finish({ ok: true, status: 200, json: async () => [{ status: 'Processing' }] });
  expect(await first).toEqual(await second);
  fetch.mockResolvedValue({ ok: true, status: 200, json: async () => [{ status: 'Released' }] });
  expect(await FrontendAPI.getRequests()).toEqual([{ status: 'Released' }]);
  expect(fetch).toHaveBeenCalledTimes(2);
});

test('failed queue reads are removed so retry makes a new request', async () => {
  fetch.mockRejectedValueOnce(new TypeError('Synthetic offline'));
  await expect(FrontendAPI.getRequests()).rejects.toMatchObject({ status: 0 });
  fetch.mockResolvedValue({ ok: true, status: 200, json: async () => [] });
  await expect(FrontendAPI.getRequests()).resolves.toEqual([]);
  expect(fetch).toHaveBeenCalledTimes(2);
});

test('workflow mutation prevents refresh from joining an older in-flight queue read', async () => {
  let finishOld;
  fetch.mockImplementationOnce(() => new Promise(resolve => { finishOld = resolve; }))
    .mockResolvedValueOnce({ ok: true, status: 200, json: async () => ({ request: { status: 'Released' } }) })
    .mockResolvedValueOnce({ ok: true, status: 200, json: async () => [{ status: 'Released' }] });
  const old = FrontendAPI.getRequests();
  await vi.waitFor(() => expect(fetch).toHaveBeenCalledOnce());
  await FrontendAPI.requestAction('synthetic', { action: 'release', expectedRevision: 2 });
  expect(await FrontendAPI.getRequests()).toEqual([{ status: 'Released' }]);
  finishOld({ ok: true, status: 200, json: async () => [{ status: 'Approved' }] });
  await old;
  expect(fetch).toHaveBeenCalledTimes(3);
});

test('a pending queue read is not delivered after an account switch', async () => {
  const original = mocks.auth.currentUser;
  let finish;
  try {
    fetch.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }));
    const old = FrontendAPI.getRequests().catch(error => error);
    await vi.waitFor(() => expect(fetch).toHaveBeenCalledOnce());
    mocks.auth.currentUser = { uid: 'other-account', getIdToken: async () => 'other-token' };
    fetch.mockResolvedValue({ ok: true, status: 200, json: async () => [] });
    await expect(FrontendAPI.getRequests()).resolves.toEqual([]);
    finish({ ok: true, status: 200, json: async () => [{ patient: 'Prior account data' }] });
    expect(await old).toMatchObject({ status: 401, message: expect.stringContaining('Account changed') });
    expect(fetch).toHaveBeenCalledTimes(2);
  } finally { mocks.auth.currentUser = original; }
});


test('fee preview is authenticated, encodes clinic selection and sends no client amount', async () => {
  fetch.mockResolvedValue({ok:true,status:200,json:async()=>({status:'success',data:{mode:'sandbox'}})});
  await expect(FrontendAPI.getAppointmentPaymentPreview({doctorId:'doctor-a',clinicName:'Synthetic & Clinic'})).resolves.toEqual({mode:'sandbox'});
  const url=new URL(fetch.mock.lastCall[0], 'http://synthetic.test');
  expect(url.pathname).toBe('/api/v1/payments/preview');
  expect(url.searchParams.get('clinicName')).toBe('Synthetic & Clinic');
  expect(url.searchParams.get('serviceId')).toBe('consultation');
  expect(url.searchParams.has('amountMinor')).toBe(false);
  expect(fetch.mock.lastCall[1].headers.Authorization).toBe('Bearer synthetic');
});

test('financial commands carry authentication and preserve exact reviewed amounts without automatic retry', async () => {
  fetch.mockResolvedValue({ok:true,status:200,json:async()=>({status:'success',data:{id:'synthetic-operation'}})});
  const command={appointmentId:'synthetic-booking',kind:'patient_cancellation',expectedRevision:3,expectedRefundMinor:25000,reason:'Synthetic billing reason',idempotencyKey:'synthetic-key'};
  await FrontendAPI.requestAppointmentRefund(command);
  expect(JSON.parse(fetch.mock.lastCall[1].body)).toEqual(command);
  expect(fetch.mock.lastCall[1].headers.Authorization).toBe('Bearer synthetic');
  fetch.mockRejectedValueOnce(new TypeError('Synthetic ambiguous refund'));
  await expect(FrontendAPI.requestAppointmentRefund(command)).rejects.toMatchObject({status:0});
  expect(fetch).toHaveBeenCalledTimes(2);
  await FrontendAPI.refreshAppointmentRefund('command/encoded','ref_synthetic');
  expect(fetch.mock.lastCall[0]).toContain('command%2Fencoded/refresh');
  expect(JSON.parse(fetch.mock.lastCall[1].body)).toEqual({providerRefundId:'ref_synthetic'});
});

test('admin audit filters are encoded and operational readiness uses the authenticated API bridge', async()=>{
  fetch.mockResolvedValue({ok:true,status:200,json:async()=>({status:'success',data:[]})});
  await FrontendAPI.adminGetAuditLogs({action:'A & B',userId:'sample user',limit:100});
  const url=new URL(fetch.mock.lastCall[0],'http://synthetic.test');
  expect(url.searchParams.get('action')).toBe('A & B');
  expect(url.searchParams.get('userId')).toBe('sample user');
  await FrontendAPI.adminGetOperations();
  expect(fetch.mock.lastCall[0]).toBe('/api/v1/admin/operations');
  expect(fetch.mock.lastCall[1].headers.Authorization).toBe('Bearer synthetic');
});

test('successful patient writes invalidate directory readers but failed writes do not',async()=>{
 const changed=vi.fn();window.addEventListener('ehr-patients-changed',changed);
 try {
  fetch.mockResolvedValue({ok:true,status:200,json:async()=>({status:'success'})});
  await FrontendAPI.createPatient({name:'Synthetic'});await FrontendAPI.updatePatient('synthetic',{name:'Updated'});
  expect(changed).toHaveBeenCalledTimes(2);
  fetch.mockResolvedValue({ok:false,status:409,json:async()=>({message:'Changed'})});
  await expect(FrontendAPI.updatePatient('synthetic',{})).rejects.toMatchObject({status:409});
  expect(changed).toHaveBeenCalledTimes(2);
 } finally { window.removeEventListener('ehr-patients-changed',changed); }
});

test('availability forwards clinic selection and cancellation retains the expected revision',async()=>{
 fetch.mockResolvedValue({ok:true,status:200,json:async()=>({slots:[]})});
 await FrontendAPI.getDoctorAvailability('doctor-a','2099-10-16',{clinicName:'Afternoon Clinic'});
 expect(new URL(fetch.mock.lastCall[0],'http://synthetic.test').searchParams.get('clinicName')).toBe('Afternoon Clinic');
 await FrontendAPI.deleteAppointment('booking',4);
 expect(JSON.parse(fetch.mock.lastCall[1].body)).toEqual({expectedRevision:4});
});

test('notification page requests encode the cursor while default callers retain the array contract',async()=>{
 fetch.mockResolvedValue({ok:true,status:200,json:async()=>({notifications:[],nextCursor:null})});
 await FrontendAPI.getNotifications({pageSize:50,cursor:'older notice'});
 const url=new URL(fetch.mock.lastCall[0],'http://local');
 expect(url.searchParams.get('pageSize')).toBe('50');expect(url.searchParams.get('cursor')).toBe('older notice');
 fetch.mockResolvedValue({ok:true,status:200,json:async()=>[]});
 await expect(FrontendAPI.getNotifications()).resolves.toEqual([]);
 expect(fetch.mock.lastCall[0]).toBe('/api/v1/notifications');
});

test('medication reconciliation retains the reviewed revision and surfaces stale conflicts',async()=>{
 fetch.mockResolvedValue({ok:true,status:200,json:async()=>({status:'success',medication:{id:'med',revision:3}})});
 const body={status:'Discontinued',reason:'Synthetic reviewed reason',expectedRevision:2};
 await expect(FrontendAPI.updateMedication('med',body)).resolves.toMatchObject({medication:{revision:3}});
 expect(JSON.parse(fetch.mock.lastCall[1].body)).toEqual(body);
 fetch.mockResolvedValue({ok:false,status:409,json:async()=>({message:'Medication changed. Refresh before reconciling it.'})});
 await expect(FrontendAPI.updateMedication('med',body)).rejects.toMatchObject({status:409});
});


test('clinical context consumes empty continuation pages and rejects repeated cursors', async () => {
  fetch.mockResolvedValueOnce({ok:true,status:200,json:async()=>({items:[],hasMore:true,nextCursor:'next'})})
    .mockResolvedValueOnce({ok:true,status:200,json:async()=>({items:[{id:'synthetic'}],hasMore:false,nextCursor:null})});
  await expect(FrontendAPI.getOrders()).resolves.toEqual([{id:'synthetic'}]);
  expect(new URL(fetch.mock.lastCall[0],'http://synthetic.test').searchParams.get('cursor')).toBe('next');
  fetch.mockResolvedValue({ok:true,status:200,json:async()=>({items:[{id:'synthetic'}],hasMore:true,nextCursor:'repeated'})});
  await expect(FrontendAPI.getOrders()).rejects.toThrow('too large');
});

test('a later page failure never returns the first page as a complete medication list', async () => {
  fetch.mockResolvedValueOnce({ok:true,status:200,json:async()=>({items:[{id:'synthetic'}],hasMore:true,nextCursor:'next'})})
    .mockResolvedValueOnce({ok:false,status:503,json:async()=>({message:'Synthetic outage'})});
  await expect(FrontendAPI.getMedications('synthetic-patient')).rejects.toMatchObject({status:503});
});

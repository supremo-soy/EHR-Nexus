import { afterEach, beforeEach, expect, test, vi } from 'vitest';
const mocks = vi.hoisted(() => ({ auth: { currentUser: { uid: 'doctor-a', getIdToken: async () => 'synthetic' }, authStateReady: async () => {} } }));
vi.mock('../frontend-web/src/lib/firebase', () => ({ auth: mocks.auth }));
import { FrontendAPI } from '../frontend-web/src/services/api.js';
let tab;
beforeEach(() => {
  vi.useFakeTimers(); tab = { closed: false, opener: window, close: vi.fn(), location: { replace: vi.fn() } };
  vi.spyOn(window, 'open').mockReturnValue(tab); vi.spyOn(window, 'alert').mockImplementation(() => {});
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, status: 200, blob: async () => new Blob(['%PDF-test']) }));
  Object.defineProperty(URL, 'createObjectURL', { configurable: true, value: vi.fn(() => 'blob:synthetic-document') });
  Object.defineProperty(URL, 'revokeObjectURL', { configurable: true, value: vi.fn() });
});
afterEach(() => { vi.clearAllTimers(); vi.useRealTimers(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });
test('document tab is reserved during the click before network work begins', async () => {
  const result = FrontendAPI.viewDocument('/api/v1/upload/test.pdf');
  expect(window.open).toHaveBeenCalledWith('about:blank', '_blank'); expect(fetch).not.toHaveBeenCalled();
  await result; expect(tab.opener).toBeNull(); expect(tab.location.replace).toHaveBeenCalledWith('blob:synthetic-document');
});
test('failed authorization closes the pending tab and displays the error', async () => {
  fetch.mockResolvedValue({ ok: false, status: 403, text: async () => JSON.stringify({ message: 'Synthetic denied document' }) });
  await FrontendAPI.viewDocument('/api/v1/upload/test.pdf');
  expect(tab.close).toHaveBeenCalledTimes(1); expect(window.alert).toHaveBeenCalledWith(expect.stringContaining('Synthetic denied'));
});
test('blocked popups fall back to a document download', async () => {
  window.open.mockReturnValue(null); const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
  await FrontendAPI.viewDocument('/api/v1/upload/test.pdf'); expect(click).toHaveBeenCalledTimes(1);
});

test('preview fetching uses the authenticated upload route and rejects unclean or unsafe content',async()=>{
 fetch.mockResolvedValue({ok:true,status:200,blob:async()=>new Blob(['synthetic'],{type:'application/pdf'})});
 const blob=await FrontendAPI.getUploadPreview('synthetic.pdf');expect(blob.type).toBe('application/pdf');
 expect(fetch.mock.lastCall[0]).toContain('/upload/synthetic.pdf');expect(fetch.mock.lastCall[1].headers.Authorization).toBe('Bearer synthetic');
 fetch.mockResolvedValue({ok:false,status:423,json:async()=>({message:'File is quarantined'})});
 await expect(FrontendAPI.getUploadPreview('synthetic.pdf')).rejects.toMatchObject({status:423});
 fetch.mockResolvedValue({ok:true,status:200,blob:async()=>new Blob(['synthetic'],{type:'text/html'})});
 await expect(FrontendAPI.getUploadPreview('synthetic.pdf')).rejects.toMatchObject({status:415});
});

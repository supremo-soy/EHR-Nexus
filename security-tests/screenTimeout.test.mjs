import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { createScreenTimeout, screenSyncKey, screenTimeoutMinutes } from '../frontend-web/src/services/screenTimeout.js';
import { normalizePreferences } from '../frontend-web/src/utils/accountPreferences.js';

let timers, state;
beforeEach(() => { vi.useFakeTimers(); vi.setSystemTime(new Date('2026-10-31T00:00:00Z')); localStorage.clear(); timers = []; });
afterEach(() => { timers.forEach(timer => timer.destroy()); localStorage.clear(); vi.useRealTimers(); });
function create(options = {}) {
  const timer = createScreenTimeout({ uid: 'sample', minutes: 15, onChange: value => { state = value; }, ...options });
  timers.push(timer); return timer;
}
function peer(key, row) { window.dispatchEvent(new StorageEvent('storage', { key, newValue: JSON.stringify({ at: Date.now(), ...row }) })); }

test('missing and invalid preferences use the existing 15-minute default', () => {
  for (const value of [undefined, null, '5', 30, 60, -1, true]) expect(screenTimeoutMinutes(value)).toBe(15);
  for (const value of [0, 5, 10, 15]) expect(normalizePreferences({ screenTimeoutMinutes: value }).screenTimeoutMinutes).toBe(value);
});
test.each([5, 10, 15])('%i minutes warns exactly one minute before locking and activity cannot unlock it', minutes => {
  create({ minutes }); vi.advanceTimersByTime((minutes - 1) * 60000 - 1000); expect(state.warning).toBe(false);
  vi.advanceTimersByTime(1000); expect(state).toMatchObject({ warning: true, countdown: 60, locked: false });
  vi.advanceTimersByTime(60000); expect(state.locked).toBe(true);
  window.dispatchEvent(new Event('keydown')); expect(state.locked).toBe(true);
});
test('stay-signed-in activity resets warning without extending the absolute deadline', () => {
  const timer = create({ minutes: 5 }); timer.updateLease({ absoluteExpiresAt: Date.now() / 1000 + 600 });
  vi.advanceTimersByTime(240000); timer.activity(true); expect(state.warning).toBe(false);
  vi.advanceTimersByTime(180000); timer.activity(true);
  vi.advanceTimersByTime(180000); expect(state).toMatchObject({ locked: true, reason: 'server' });
});
test('disabling optional lock still warns and locks for server inactivity', () => {
  const timer = create({ minutes: 0 });
  timer.updateLease({ expiresAt: Date.now() / 1000 + 900, absoluteExpiresAt: Date.now() / 1000 + 28800 });
  vi.advanceTimersByTime(840000); expect(state).toMatchObject({ warning: true, reason: 'server' });
  vi.advanceTimersByTime(60000); expect(state.locked).toBe(true);
});
test('an earlier server lease overrides the chosen duration', () => {
  const timer = create({ minutes: 15 }); timer.updateLease({ expiresAt: Date.now() / 1000 + 120 });
  vi.advanceTimersByTime(120000); expect(state).toMatchObject({ locked: true, reason: 'server' });
});
test('changing duration applies to existing inactivity without resetting it', () => {
  const timer = create(); vi.advanceTimersByTime(600000); timer.updateMinutes(5); expect(state.locked).toBe(true);
  timer.updateMinutes(0); expect(state.locked).toBe(true);
});
test('hidden/sleeping tab checks wall clock before accepting new activity', () => {
  create({ minutes: 5 }); vi.setSystemTime(Date.now() + 600000);
  window.dispatchEvent(new Event('pointerdown')); expect(state.locked).toBe(true);
});
test('cross-tab activity extends inactivity, but a lock and unlock hint never bypass confirmation', () => {
  const confirm = vi.fn(); create({ minutes: 5, onPeerUnlock: confirm });
  vi.advanceTimersByTime(180000); peer(screenSyncKey('sample'), { type: 'activity' });
  vi.advanceTimersByTime(60000); expect(state.warning).toBe(false);
  peer(screenSyncKey('sample'), { type: 'lock' }); expect(state.locked).toBe(true);
  peer(screenSyncKey('sample'), { type: 'activity' }); expect(state.locked).toBe(true);
  peer(screenSyncKey('sample'), { type: 'unlock' }); expect(confirm).toHaveBeenCalledOnce(); expect(state.locked).toBe(true);
});
test('remote preferences are account scoped, revision ordered and bounded by policy', () => {
  const preference = vi.fn(); create({ onPreference: preference });
  peer('ehr-screen-preference:other', { type: 'preference', revision: 9, minutes: 5 }); expect(preference).not.toHaveBeenCalled();
  peer('ehr-screen-preference:sample', { type: 'preference', revision: 3, minutes: 10 }); expect(preference).toHaveBeenLastCalledWith(10);
  peer('ehr-screen-preference:sample', { type: 'preference', revision: 2, minutes: 5 }); expect(preference).toHaveBeenCalledOnce();
  peer('ehr-screen-preference:sample', { type: 'preference', revision: 4, minutes: 60 }); expect(preference).toHaveBeenLastCalledWith(15);
});
test('a reload restores a lock and user activity cannot clear it; verified recovery can', () => {
  localStorage.setItem(screenSyncKey('sample'), JSON.stringify({ type: 'lock', at: Date.now() - 300000 }));
  const timer = create(); expect(state.locked).toBe(true); timer.activity(true); expect(state.locked).toBe(true);
  timer.unlock(); expect(state.locked).toBe(false);
});
test('storage unavailable still enforces the in-memory timeout and cleans up listeners', () => {
  const storage = { getItem() { throw Error('disabled'); }, setItem() { throw Error('disabled'); } };
  const callback = vi.fn(); const timer = create({ minutes: 5, storage, onChange: callback });
  vi.advanceTimersByTime(300000); expect(callback.mock.lastCall[0].locked).toBe(true);
  timer.destroy(); callback.mockClear(); vi.advanceTimersByTime(60000); window.dispatchEvent(new Event('keydown')); expect(callback).not.toHaveBeenCalled();
});


test('disabled optional timeout does not invent a 15-minute browser deadline', () => {
 create({minutes:0}); vi.advanceTimersByTime(3600000);
 expect(state).toMatchObject({locked:false,warning:false});
});

test('disabled timeout follows the actual valid lease beyond fifteen minutes', () => {
 const timer=create({minutes:0}); const start=Date.now()/1000;
 timer.updateLease({expiresAt:start+1800,absoluteExpiresAt:start+28800});
 vi.advanceTimersByTime(900000);expect(state).toMatchObject({locked:false,warning:false});
 vi.advanceTimersByTime(840000);expect(state).toMatchObject({locked:false,warning:true,countdown:60,reason:'server'});
 vi.advanceTimersByTime(60000);expect(state).toMatchObject({locked:true,reason:'server'});
});

test('disabling before the warning removes the optional deadline without resetting activity', () => {
 const timer=create({minutes:5});const start=Date.now()/1000;
 timer.updateLease({expiresAt:start+900});
 vi.advanceTimersByTime(240000);expect(state.warning).toBe(true);
 timer.updateMinutes(0);expect(state.warning).toBe(false);
 vi.advanceTimersByTime(60000);expect(state.locked).toBe(false);
 vi.advanceTimersByTime(600000);expect(state).toMatchObject({locked:true,reason:'server'});
});

test('a remote disabled preference applies immediately and ignores stale optional locks, but honors server locks', () => {
 create({minutes:5});
 peer('ehr-screen-preference:sample',{type:'preference',revision:1,minutes:0});
 vi.advanceTimersByTime(900000);expect(state.locked).toBe(false);
 peer(screenSyncKey('sample'),{type:'lock',reason:'screen'});expect(state.locked).toBe(false);
 peer(screenSyncKey('sample'),{type:'lock',reason:'server'});expect(state).toMatchObject({locked:true,reason:'server'});
});

test('disabled optional timeout never overrides the eight-hour server deadline', () => {
 const timer=create({minutes:0});const start=Date.now()/1000;
 timer.updateLease({expiresAt:start+900,absoluteExpiresAt:start+28800});
 for(let minute=1;minute<=479;minute++){
  vi.advanceTimersByTime(60000);
  timer.updateLease({expiresAt:start+minute*60+900,absoluteExpiresAt:start+28800});
 }
 expect(state).toMatchObject({locked:false,warning:true,countdown:60,reason:'server'});
 vi.advanceTimersByTime(60000);expect(state).toMatchObject({locked:true,reason:'server'});
});


test('disabled setting ignores a saved optional lock on reload but retains a saved server block', () => {
 localStorage.setItem(screenSyncKey('sample'),JSON.stringify({type:'lock',reason:'screen',at:Date.now()-300000}));
 const timer=create({minutes:0});expect(state).toMatchObject({locked:false,warning:false});timer.destroy();
 localStorage.setItem(screenSyncKey('sample'),JSON.stringify({type:'lock',reason:'server',at:Date.now()-300000}));
 create({minutes:0});expect(state).toMatchObject({locked:true,reason:'server'});
});


test('server-confirmed disabled policy removes both previously configured deadlines',()=>{
 const timer=create({minutes:0});const start=Date.now()/1000;
 timer.updateLease({expiresAt:start+900,absoluteExpiresAt:start+28800});
 vi.advanceTimersByTime(840000);expect(state.warning).toBe(true);
 timer.updateLease({timeoutsDisabled:true,expiresAt:null,absoluteExpiresAt:null,authTime:start});
 vi.advanceTimersByTime(9*3600000);expect(state).toMatchObject({locked:false,warning:false});
 timer.lock('server');expect(state.locked).toBe(true);
});

test('null deadlines without an explicit disabled policy do not clear an existing server lease',()=>{
 const timer=create({minutes:0});const start=Date.now()/1000;
 timer.updateLease({expiresAt:start+900,absoluteExpiresAt:start+28800});
 timer.updateLease({expiresAt:null,absoluteExpiresAt:null});
 vi.advanceTimersByTime(900000);expect(state).toMatchObject({locked:true,reason:'server'});
});

test('reenabling a timed server policy reinstates actual session expiry',()=>{
 const timer=create({minutes:0});const start=Date.now()/1000;
 timer.updateLease({timeoutsDisabled:true,expiresAt:null,absoluteExpiresAt:null});
 vi.advanceTimersByTime(3600000);
 timer.updateLease({timeoutsDisabled:false,expiresAt:start+3600+900,absoluteExpiresAt:start+28800});
 vi.advanceTimersByTime(900000);expect(state).toMatchObject({locked:true,reason:'server'});
});


test('stale policy revisions and old authentication generations cannot replace current deadlines',()=>{
 const timer=create({minutes:0});const start=Date.now()/1000;
 timer.updateLease({timeoutsDisabled:true,expiresAt:null,absoluteExpiresAt:null,authTime:start,policyRevision:2});
 timer.updateLease({timeoutsDisabled:false,expiresAt:start+900,absoluteExpiresAt:start+28800,authTime:start,policyRevision:1});
 timer.updateLease({timeoutsDisabled:false,expiresAt:start+900,absoluteExpiresAt:start+28800,authTime:start-1,policyRevision:2});
 vi.advanceTimersByTime(9*3600000);expect(state).toMatchObject({locked:false,warning:false});
});

test('compact tables and navigation are the default layout; a saved comfortable choice is kept', () => {
  expect(normalizePreferences({}).density).toBe('compact');
  expect(normalizePreferences({ density: 'comfortable' }).density).toBe('comfortable');
});

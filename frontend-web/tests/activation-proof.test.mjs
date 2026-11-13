import test from 'node:test';
import assert from 'node:assert/strict';
import {readActivationProof, markPasswordConfigured, clearActivationProof} from '../src/services/activationProof.js';

test('doctor setup code stays in tab storage until password setup, then is removed', () => {
  const storage = new Map();
  globalThis.sessionStorage = {setItem: (k, v) => storage.set(k, v), getItem: k => storage.get(k) ?? null, removeItem: k => storage.delete(k)};
  globalThis.window = {location: {hash: `#invitation=${'a'.repeat(64)}&token=${'b'.repeat(43)}&oobCode=synthetic-code`}};
  assert.equal(readActivationProof('doctor').passwordSetupCode, 'synthetic-code');
  window.location.hash = '';
  markPasswordConfigured('doctor');
  const saved = readActivationProof('doctor');
  assert.equal(saved.passwordSetupCode, undefined);
  assert.equal(saved.passwordConfigured, true);
  clearActivationProof('doctor');
  assert.deepEqual(readActivationProof('doctor'), {});
});

test('other account types do not retain a password setup code', () => {
  const storage = new Map();
  globalThis.sessionStorage = {setItem: (k, v) => storage.set(k, v), getItem: k => storage.get(k) ?? null, removeItem: k => storage.delete(k)};
  globalThis.window = {location: {hash: `#invitation=${'a'.repeat(64)}&token=${'b'.repeat(43)}&oobCode=synthetic-code`}};
  assert.equal(readActivationProof('secretary').passwordSetupCode, undefined);
});

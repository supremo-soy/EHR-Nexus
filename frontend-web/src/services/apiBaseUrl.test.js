import test from 'node:test';
import assert from 'node:assert/strict';
import { isNgrokApiRequest } from './apiBaseUrl.js';

const page = 'https://ehr-nexus.vercel.app/';
const api = 'https://clinic.ngrok-free.dev/api/v1';

test('identifies requests to the configured ngrok API', () => {
  assert.equal(isNgrokApiRequest(`${api}/profile`, api, page), true);
  assert.equal(isNgrokApiRequest('https://clinic.ngrok-free.app/api/v1/profile', 'https://clinic.ngrok-free.app/api/v1', page), true);
});

test('does not add the tunnel header to other destinations', () => {
  assert.equal(isNgrokApiRequest('https://other.ngrok-free.dev/api/v1/profile', api, page), false);
  assert.equal(isNgrokApiRequest('https://clinic.ngrok-free.dev.attacker.example/api/v1', api, page), false);
  assert.equal(isNgrokApiRequest('https://api.example.com/api/v1/profile', 'https://api.example.com/api/v1', page), false);
  assert.equal(isNgrokApiRequest('http://localhost:5000/api/v1/profile', 'http://localhost:5000/api/v1', page), false);
});

import test from 'node:test';
import assert from 'node:assert/strict';
import {filterDoctorInvitations, pageDoctorInvitations} from '../src/utils/doctorInvitations.js';

const rows = [
  {name: 'Alex', email: 'alex@example.test', clinic: 'North', state: 'revoked'},
  {name: 'Blair', email: 'blair@example.test', clinic: 'South', state: 'pending'},
  {name: 'Casey', email: 'casey@example.test', clinic: 'North', state: 'awaiting-approval'},
  {name: 'Dana', email: 'dana@example.test', clinic: 'South', state: 'pending', deliveryState: 'unconfirmed'},
];

test('search, status filters and attention ordering work together', () => {
  assert.deepEqual(filterDoctorInvitations(rows, ' NORTH ', 'all').map(row => row.name), ['Casey', 'Alex']);
  assert.deepEqual(filterDoctorInvitations(rows, 'example.test', 'pending').map(row => row.name), ['Blair', 'Dana']);
  assert.deepEqual(filterDoctorInvitations(rows, '', 'attention').map(row => row.name), ['Casey', 'Dana']);
  assert.deepEqual(filterDoctorInvitations(rows, 'not found', 'all'), []);
});

test('pagination clamps the page after results change', () => {
  const many = Array.from({length: 12}, (_, id) => ({id}));
  assert.deepEqual(pageDoctorInvitations(many, 2).rows.map(row => row.id), [5, 6, 7, 8, 9]);
  assert.equal(pageDoctorInvitations(many.slice(0, 2), 3).currentPage, 1);
  assert.deepEqual(pageDoctorInvitations([], 2), {currentPage: 1, pageCount: 1, rows: []});
});

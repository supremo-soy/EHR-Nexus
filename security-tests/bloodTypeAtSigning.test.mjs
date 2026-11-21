import { expect, test } from 'vitest';
import { BLOOD_TYPES, completionPatientUpdate } from '../frontend-web/src/utils/clinicalCommands.js';

test('a blood type chosen in the consultation is saved when the visit is signed', () => {
  expect(completionPatientUpdate({}, { bloodType: 'O+' })).toMatchObject({ bloodType: 'O+' });
});
test('an untouched blood type is not sent, so the recorded value is kept', () => {
  expect(completionPatientUpdate({ bloodType: 'A-' }, {})).not.toHaveProperty('bloodType');
});
test('the choices match the server list', () => {
  expect(BLOOD_TYPES).toEqual(['unknown', 'A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']);
});

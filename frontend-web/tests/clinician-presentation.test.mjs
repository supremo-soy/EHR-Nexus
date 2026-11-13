import test from 'node:test';
import assert from 'node:assert/strict';
import {presentAppointment} from '../src/utils/appointmentPresentation.js';

test('a profile-resolved clinician name is labelled as a current profile', () => {
  const row = presentAppointment({doctorId: 'doctor-a', doctorName: 'Synthetic Doctor', doctorNameSource: 'current-profile'});
  assert.equal(row.doctorLabel, 'Synthetic Doctor (current profile)');
});

test('a recorded name is unchanged and an unidentifiable doctor is not guessed', () => {
  assert.equal(presentAppointment({doctorId: 'doctor-a', doctorName: 'Recorded Doctor'}).doctorLabel, 'Recorded Doctor');
  assert.equal(presentAppointment({doctorId: 'doctor-a', doctorName: 'doctor-a'}).doctorLabel, 'Clinician not recorded');
});

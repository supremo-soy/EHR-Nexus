import { expect, test } from 'vitest';
import { passwordChecks, passwordProblem } from '../frontend-web/src/utils/passwordRules.js';

test('a password needs 8 characters, a letter and a number, and must not be the email', () => {
  expect(passwordProblem('clinic2026', 'staff@example.test')).toBe('');
  expect(passwordProblem('short1', '')).toContain('8 characters');
  expect(passwordProblem('12345678', '')).toContain('letter');
  expect(passwordProblem('onlyletters', '')).toContain('number');
  expect(passwordProblem('Staff1@example.test', 'staff1@example.test')).toContain('email');
});
test('the checklist marks each rule as it is met', () => {
  expect(passwordChecks('', '').every(check => !check.ok)).toBe(true);
  expect(passwordChecks('abc', '').filter(check => check.ok).map(check => check.key)).toEqual(['letter', 'email']);
  expect(passwordChecks('Mabuhay2026', 'doc@example.test').every(check => check.ok)).toBe(true);
});

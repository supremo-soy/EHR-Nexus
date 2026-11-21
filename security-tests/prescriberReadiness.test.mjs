import { expect, test } from 'vitest';
import { signingReadiness } from '../frontend-web/src/utils/prescriberReadiness.js';

test('a doctor is ready to sign with a PRC number (or license) and a saved signature', () => {
  expect(signingReadiness({ prcNumber: '0012345', signatureUrl: 'data:image/png;base64,AAAA' })).toEqual([]);
  expect(signingReadiness({ license: 'LIC-9', signatureUrl: '/uploads/signature.png' })).toEqual([]);
});

test('missing registration or signature is named so the doctor can fix it before signing', () => {
  expect(signingReadiness({ prcNumber: '   ', signatureUrl: 'data:image/png;base64,AAAA' })).toEqual(['PRC number']);
  expect(signingReadiness({ prcNumber: '0012345', signatureUrl: '' })).toEqual(['saved signature']);
  expect(signingReadiness({})).toEqual(['PRC number', 'saved signature']);
  expect(signingReadiness(null)).toEqual(['PRC number', 'saved signature']);
});

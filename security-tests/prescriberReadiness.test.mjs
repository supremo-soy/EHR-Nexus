import { expect, test } from 'vitest';
import { signingReadiness } from '../frontend-web/src/utils/prescriberReadiness.js';

test('a doctor is ready to sign with a PRC number (or license), a PTR number and a saved signature', () => {
  expect(signingReadiness({ prcNumber: '0012345', ptrNumber: '7654321', signatureUrl: 'data:image/png;base64,AAAA' })).toEqual([]);
  expect(signingReadiness({ license: 'LIC-9', ptrNumber: '7654321', signatureUrl: '/uploads/signature.png' })).toEqual([]);
});

test('missing registration or signature is named so the doctor can fix it before signing', () => {
  expect(signingReadiness({ prcNumber: '   ', ptrNumber: '7654321', signatureUrl: 'data:image/png;base64,AAAA' })).toEqual(['PRC number']);
  expect(signingReadiness({ prcNumber: '0012345', signatureUrl: 'data:image/png;base64,AAAA' })).toEqual(['PTR number']);
  expect(signingReadiness({ prcNumber: '0012345', ptrNumber: '7654321', signatureUrl: '' })).toEqual(['saved signature']);
  expect(signingReadiness({})).toEqual(['PRC number', 'PTR number', 'saved signature']);
  expect(signingReadiness(null)).toEqual(['PRC number', 'PTR number', 'saved signature']);
});

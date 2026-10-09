import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  resolve: { alias: { 'firebase/firestore': fileURLToPath(new URL('../frontend-web/node_modules/firebase/firestore/dist/index.mjs', import.meta.url)), 'firebase/auth': fileURLToPath(new URL('../frontend-web/node_modules/firebase/auth/dist/index.mjs', import.meta.url)), 'react-router-dom': fileURLToPath(new URL('../frontend-web/node_modules/react-router-dom/dist/index.mjs', import.meta.url)) } },
  test: { environment: 'jsdom', include: ['clinicalDraft.test.mjs', 'draftApiIdentity.test.mjs', 'encounterCompletion.test.mjs', 'phase3Clinical.test.mjs', 'phase4Api.test.mjs', 'phase4UI.test.mjs', 'phase4Session.test.mjs', 'patientAppointments.test.mjs', 'diagnosticSupport.test.mjs', 'loginFlow.test.mjs'] },
});

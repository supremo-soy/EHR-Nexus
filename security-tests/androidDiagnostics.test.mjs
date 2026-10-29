import { readFileSync } from 'node:fs';
import { expect, test, vi } from 'vitest';
import { analyzeDiagnostics } from '../frontend-web/src/utils/diagnosticAnalysis.js';
import { diagnosticInputIssues } from '../frontend-web/src/utils/diagnosticInputs.js';
const fixture = JSON.parse(readFileSync('fixtures/android-diagnostic-contract.json', 'utf8'));
test('native diagnostic snapshot retains the same accepted units, explicit false and unknown fields on web', () => {
  expect(diagnosticInputIssues(fixture.analysis.current)).toEqual([]);
  expect(fixture.analysis.current.isPregnant).toBeNull();
  expect(fixture.analysis.current.supplementalOxygen).toBe(false);
  expect(fixture.source.biomarkers[0].source).toEqual({ page: 1, line: 3 });
});
test('resuming a known slow task never submits another analysis and retains the full result contract', async () => {
  const pending = { correlateDiagnostics: vi.fn(), getTaskStatus: vi.fn(async () => ({ status: 'PENDING' })) };
  const first = await analyzeDiagnostics(pending, { patientId: 'record-a', current: fixture.analysis.current, taskId: 'retained-task', timeoutMs: 0 });
  expect(first).toMatchObject({ status: 'pending', taskId: 'retained-task' });
  expect(pending.correlateDiagnostics).not.toHaveBeenCalled();
  const result = { condition: 'Synthetic candidate', predictionId: 'prediction', contextHash: 'context', findingEvidence: [{ assertion: 'negated', temporality: 'historical', experiencer: 'family' }], coverage: { abstained: true }, reviewedLabContext: [fixture.source.biomarkers[0]], news2Risk: { score: null }, provenance: { engineVersion: 'synthetic' } };
  pending.getTaskStatus.mockResolvedValue({ status: 'SUCCESS', result: [result] });
  const resumed = await analyzeDiagnostics(pending, { patientId: 'record-a', current: fixture.analysis.current, taskId: first.taskId });
  expect(resumed.correlations).toEqual([{ ...result, taskId: 'retained-task' }]);
  expect(pending.correlateDiagnostics).not.toHaveBeenCalled();
});
test('invalid measurements cannot start an analysis and cancelled results cannot become current evidence', async () => {
  const api = { correlateDiagnostics: vi.fn(), getTaskStatus: vi.fn() };
  const invalid = await analyzeDiagnostics(api, { patientId: 'record-a', current: { ...fixture.analysis.current, hr: true } });
  expect(invalid.status).toBe('invalid-input'); expect(api.correlateDiagnostics).not.toHaveBeenCalled();
  expect(await analyzeDiagnostics(api, { patientId: 'record-a', current: fixture.analysis.current, taskId: 'retained-task', isCurrent: () => false })).toEqual({ status: 'cancelled' });
  expect(api.getTaskStatus).not.toHaveBeenCalled();
});

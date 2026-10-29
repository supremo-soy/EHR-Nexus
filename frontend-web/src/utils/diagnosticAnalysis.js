import { diagnosticInputIssues } from './diagnosticInputs';
// Poll the durable calculation without turning failures or timeouts into no-match results.
export async function analyzeDiagnostics(api, { patientId, current, taskId, requestId, onTaskId, isCurrent = () => true, timeoutMs = 120000, intervalMs = 1000 }) {
  if (!isCurrent()) return {status:'cancelled'};
  const issues = diagnosticInputIssues(current);
  if (issues.length) return {status:'invalid-input', issues, correlations:[]};
  if (!taskId) {
    const args = [{id:patientId}, [], current];
    if (requestId) args.push(requestId);
    const response = await api.correlateDiagnostics(...args);
    if (!isCurrent()) return {status:'cancelled'};
    if (response.status === 'accepted' && response.taskId) {
      taskId = response.taskId;
      onTaskId?.(taskId);
    } else if (Array.isArray(response.correlations)) {
      return {status:'success', correlations:response.correlations};
    } else {
      throw new Error('The diagnostic service returned an unreadable result. Please retry.');
    }
  }
  const started = Date.now();
  while (isCurrent()) {
    const task = await api.getTaskStatus(taskId);
    if (!isCurrent()) return {status:'cancelled'};
    if (task.status === 'SUCCESS') {
      if (!Array.isArray(task.result)) throw new Error('The completed calculation returned an unreadable result.');
      return {status:'success', taskId, correlations:task.result.map(item=>({...item,taskId}))};
    }
    if (task.status === 'FAILED') {
      const error = new Error('The diagnostic calculation failed. Check the worker and AI service, then retry.');
      error.restartTask = true;
      throw error;
    }
    if (!['PENDING','RUNNING'].includes(task.status)) throw new Error('The diagnostic job has an unexpected status. Please reload.');
    if (Date.now() - started >= timeoutMs) return {status:'pending', taskId, correlations:[]};
    await new Promise(resolve=>setTimeout(resolve,intervalMs));
  }
  return {status:'cancelled'};
}

export function hasDiagnosticFindings(data = {}) {
  return [data.subjective, data.objective].some(value => String(value || '').replace(/<[^>]*>/g,' ').replace(/&nbsp;|&#160;/g,' ').trim());
}

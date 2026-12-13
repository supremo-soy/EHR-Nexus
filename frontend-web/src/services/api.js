// Backward-compatible facade. Domain implementations share one transport/session boundary.
import {ApiError} from './transport';
import {saveView} from '../utils/viewCache';
import {auth} from '../lib/firebase';
import {FrontendAPI} from './registry';
export {ApiError,checkedJson} from './transport';
export {FrontendAPI} from './registry';
import {paymentsAPI} from './domains/payments';
import {schedulingAPI} from './domains/scheduling';
import {patientsAPI} from './domains/patients';
import {accountsAPI} from './domains/accounts';
import {clinicalAPI} from './domains/clinical';
import {documentsAPI} from './domains/documents';
import {administrationAPI} from './domains/administration';
Object.assign(FrontendAPI,paymentsAPI,schedulingAPI,patientsAPI,accountsAPI,clinicalAPI,documentsAPI,administrationAPI);


// Screens that open with the last data shown (utils/viewCache): full, unfiltered reads only.
function rememberedScreen(operation, args) {
  if (operation === 'getAppointments' || operation === 'getOrders' || operation === 'getRequests') return args.length ? null : operation;
  if (operation === 'getDashboardData') return 'getDashboardData';
  if (operation === 'getPatients') return !args.length || !args[0] || !Object.keys(args[0]).length ? 'getPatients' : null;
  if (operation === 'getConsultations') return typeof args[0] === 'string' ? 'getConsultations:' + args[0] : null;
  return null;
}

const latestCalls = new Map();
for (const [operation, action] of Object.entries(FrontendAPI)) {
  FrontendAPI[operation] = async (...args) => {
    const call = (latestCalls.get(operation) || 0) + 1;
    latestCalls.set(operation, call);
    try {
      const result = await action(...args);
      const screen = rememberedScreen(operation, args);
      if (screen) saveView(screen, result, auth.currentUser?.uid);
      return result;
    } catch (cause) {
      const error = cause instanceof ApiError ? cause : new ApiError('The request could not complete. Refresh records before retrying.');
      if (latestCalls.get(operation) === call) window.dispatchEvent(new CustomEvent('api-failed', { detail: { operation, error } }));
      throw error;
    }
  };
}

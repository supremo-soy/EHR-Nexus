// Retain useful diagnostics without logging exceptions, payloads or URLs.
export function reportClientFailure(operation,error){
 const name=typeof operation==='string'&&/^[A-Za-z][A-Za-z0-9_-]{0,63}$/.test(operation)?operation:'client_operation';
 const requestId=typeof error?.requestId==='string'&&/^[a-f0-9]{32}$/.test(error.requestId)?error.requestId:undefined;
 console.warn('EHR operation failed',{operation:name,status:Number.isInteger(error?.status)?error.status:0,...(requestId?{requestId}:{})});
}

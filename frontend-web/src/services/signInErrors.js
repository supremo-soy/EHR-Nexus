export function profileSignInError(error) {
  if (error?.status === 403) return 'Your account does not have access to a supported portal. Contact the clinic administrator.';
  if (error?.status === 0) return 'Cannot connect to the EHR Nexus Backend. Start the system with START_NEXUS.bat, then try signing in again.';
  if (error?.status === 409) return 'This account has too many open sessions. Sign out on another device or browser, then try again.';
  if (error?.status === 408) return 'Account verification timed out. Check that the backend is running, then try again.';
  if (error?.status >= 500) return 'Account verification is temporarily unavailable. Please try again.';
  return 'Your account permissions could not be verified. Please try again.';
}

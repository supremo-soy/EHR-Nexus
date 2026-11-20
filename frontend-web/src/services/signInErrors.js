export function profileSignInError(error) {
  if (error?.status === 403) return 'Your account does not have access to a supported portal. Contact the clinic administrator.';
  if (error?.status === 0) return 'Cannot connect to the EHR Nexus Backend. Start the system with START_NEXUS.bat, then try signing in again.';
  if (error?.status === 409) return 'This account has too many open sessions. Sign out on another device or browser, then try again.';
  if (error?.status === 408) return 'Account verification timed out. Check that the backend is running, then try again.';
  if (error?.status === 429) return 'The clinic database has reached its usage limit for now (Firebase quota). Try again later, or check the Firebase usage page.';
  if (error?.status >= 500) return 'The server is busy or still starting. Wait a few seconds, then sign in again.';
  return 'Your account permissions could not be verified. Please try again.';
}

export function profileSignInError(error) {
  if (error?.status === 403) return 'Your account does not have access to a supported portal. Contact the clinic administrator.';
  if (error?.status === 0) return 'EHR Nexus could not be reached. Check your internet connection and try again in a few minutes.';
  if (error?.status === 409) return 'This account has too many open sessions. Sign out on another device or browser, then try again.';
  if (error?.status === 408) return 'Signing in took too long. Check your internet connection, then try again.';
  if (error?.code === 'DAILY_LIMIT') return "EHR Nexus has reached today's usage limit. Service resumes at 4:00 PM (Philippine time).";
  if (error?.status === 429) return 'Too many sign-in attempts. Wait a minute, then try again.';
  if (error?.status >= 500) return 'The server is busy or still starting. Wait a few seconds, then sign in again.';
  return 'Your account permissions could not be verified. Please try again.';
}

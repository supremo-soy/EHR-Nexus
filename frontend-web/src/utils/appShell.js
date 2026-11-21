// EHR Nexus Web (the Android app that shows this website) adds this marker to its user agent.
export const ANDROID_APP_MARKER = /\bEHRNexusAndroidWeb\/[\w.-]+/;

export function inAndroidApp(userAgent = typeof navigator === 'undefined' ? '' : navigator.userAgent) {
  return ANDROID_APP_MARKER.test(String(userAgent || ''));
}

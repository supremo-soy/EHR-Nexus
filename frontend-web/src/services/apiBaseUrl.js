// Local development uses Vite's same-origin proxy. Explicit remote/production
// API destinations remain unchanged.
export function resolveApiBaseUrl(configured, development = false) {
  if (development) {
    if (!configured || configured === '/api/v1') return '/api/v1';
    try {
      const url = new URL(configured);
      if (url.protocol === 'http:' && ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname)
          && url.port === '5000' && url.pathname.replace(/\/$/, '') === '/api/v1'
          && !url.username && !url.password && !url.search && !url.hash) return '/api/v1';
    } catch {
      // Relative or custom endpoints are preserved.
    }
  }
  return configured || 'http://localhost:5000/api/v1';
}

// ngrok's free development tunnel may return an interstitial instead of API
// JSON. Send its documented client header only to the configured tunnel.
export function isNgrokApiRequest(requestUrl, apiBaseUrl, pageUrl) {
  try {
    const api = new URL(apiBaseUrl, pageUrl);
    const request = new URL(requestUrl, pageUrl);
    return api.protocol === 'https:' && request.origin === api.origin
      && /\.(?:ngrok-free\.(?:app|dev)|ngrok\.(?:app|io))$/i.test(api.hostname);
  } catch {
    return false;
  }
}

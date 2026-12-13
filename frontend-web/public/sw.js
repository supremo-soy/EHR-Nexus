/*
 * EHR Nexus program-file cache. Keeps the website's own code, styles and brand images on the device so
 * the app opens without downloading them again. Patient data is never stored here: only same-site
 * GET requests for the page and its files are handled; the API is a different site and passes through.
 *   - /assets/*  (versioned names): cache first;
 *   - /brand/*   : cached copy at once, refreshed in the background;
 *   - pages      : network first, the cached page only when offline.
 */
const CACHE = 'ehr-nexus-shell-v1';

self.addEventListener('install', () => self.skipWaiting());

self.addEventListener('activate', event => {
  event.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(key => key.startsWith('ehr-nexus-shell-') && key !== CACHE).map(key => caches.delete(key))))
    .then(() => self.clients.claim()));
});

self.addEventListener('fetch', event => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;            // the API and Firebase are never cached here

  if (request.mode === 'navigate') {
    event.respondWith(fetch(request).then(response => {
      if (response.ok) { const copy = response.clone(); caches.open(CACHE).then(cache => cache.put('/index.html', copy)); }
      return response;
    }).catch(() => caches.match('/index.html').then(cached => cached || Response.error())));
    return;
  }
  if (url.pathname.startsWith('/assets/')) {
    event.respondWith(caches.match(request).then(cached => cached || fetch(request).then(response => {
      if (response.ok) { const copy = response.clone(); caches.open(CACHE).then(cache => cache.put(request, copy)); }
      return response;
    })));
    return;
  }
  if (url.pathname.startsWith('/brand/')) {
    event.respondWith(caches.open(CACHE).then(cache => cache.match(request).then(cached => {
      const fresh = fetch(request).then(response => { if (response.ok) cache.put(request, response.clone()); return response; });
      return cached || fresh;
    })));
  }
});

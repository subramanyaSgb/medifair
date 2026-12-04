const CACHE = 'medifair-shell-0.2.45';
const SHELL = ['/', '/manifest.webmanifest', '/assets/react.js', '/assets/react-dom.js',
  '/assets/view.js?v=0.2.45', '/assets/release.js?v=0.2.45', '/assets/capture.js?v=0.2.45', '/assets/arithmetic-pdf.js?v=0.2.45', '/assets/hospital-room.js?v=0.2.45',
  '/assets/medifair.js?v=0.2.45', '/assets/pwa.js?v=0.2.45', '/assets/app.css?v=0.2.45', '/assets/fonts.css',
  '/assets/icons/icon-192.png', '/assets/icons/icon-512.png',
  ...[400,500,600,700].map(weight => `/assets/fonts/ibm-plex-sans-latin-${weight}-normal.woff2`),
  ...[400,500,600].map(weight => `/assets/fonts/ibm-plex-mono-latin-${weight}-normal.woff2`)];
self.addEventListener('install', event => { event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(SHELL))); });
// Updates activate when existing windows close, preserving in-memory bills.
self.addEventListener('activate', event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(key => key.startsWith('medifair-shell-') && key !== CACHE).map(key => caches.delete(key)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', event => {
  const request = event.request, url = new URL(request.url);
  // Never cache bill requests, API responses, or arbitrary URLs.
  if (request.method !== 'GET' || url.origin !== self.location.origin || url.pathname.startsWith('/api/') || url.pathname === '/healthz') return;
  if (request.mode === 'navigate' && url.pathname === '/') {
    event.respondWith(fetch(request).catch(() => caches.open(CACHE).then(cache => cache.match('/'))));
  } else if (SHELL.includes(url.pathname + url.search)) {
    event.respondWith(fetch(request).catch(() => caches.open(CACHE).then(cache => cache.match(request))));
  }
});

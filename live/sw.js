// Minimal service worker so the live page installs as an app (iPhone, Android, Mac).
// It caches nothing: prices always come fresh from the server.
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', () => {});

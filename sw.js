/* Actualitat Diària · service worker
   Sempre demana primer la versió del servidor (així surt l'edició del dia) i, si no hi ha
   connexió, mostra l'última que s'ha llegit. */
const C = 'actualitat-v1';
const CORE = ['./', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'icon-maskable-512.png',
  'apple-touch-icon.png', 'disseny.css', 'almanac.css', 'astrolabi.css', 'inici.js', 'disseny.js'];
self.addEventListener('install', e => {
  e.waitUntil(caches.open(C).then(c => c.addAll(CORE)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys()
    .then(k => Promise.all(k.filter(x => x.startsWith('actualitat-') && x !== C).map(x => caches.delete(x))))
    .then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const mateix = new URL(req.url).origin === self.location.origin;
  const xarxa = mateix ? fetch(req, { cache: 'no-cache' }) : fetch(req);
  e.respondWith(xarxa.then(r => {
    if (r.ok || r.type === 'opaque') { const cp = r.clone(); caches.open(C).then(c => c.put(req, cp)); }
    return r;
  }).catch(() => caches.match(req, { ignoreSearch: true })
    .then(r => r || (req.mode === 'navigate' ? caches.match('./') : undefined))));
});

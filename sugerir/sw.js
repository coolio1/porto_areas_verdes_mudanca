// Service worker da App «Porto Verde»: shell em cache; contributos e fotos network-first, com a última lista guardada (modo sem ligação).
const V = 'pv-sugerir-v1';
const SHELL = ['./'];
self.addEventListener('install', e => { e.waitUntil(caches.open(V).then(c => c.addAll(SHELL))); self.skipWaiting(); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V).map(k => caches.delete(k))))); self.clients.claim(); });
self.addEventListener('fetch', e => {
  const r = e.request;
  if (r.method !== 'GET') return;
  const u = new URL(r.url);
  const rede = u.pathname.includes('/api/contributos') || u.pathname.includes('/fotos/');
  if (rede) {
    e.respondWith(fetch(r).then(res => { if (res.status === 200) { const c = res.clone(); caches.open(V).then(x => x.put(r, c)); } return res; }).catch(() => caches.match(r)));
  } else if (u.origin === location.origin) {
    e.respondWith(fetch(r).catch(() => caches.match(r)));
  }
});

// Service worker da App «Porto Verde»: shell em cache; contributos e fotos network-first, com a última lista guardada (modo sem ligação).
const V = 'pv-imagina-v2';
const SHELL = ['./'];
self.addEventListener('install', e => { e.waitUntil(caches.open(V).then(c => c.addAll(SHELL))); self.skipWaiting(); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V).map(k => caches.delete(k))))); self.clients.claim(); });
self.addEventListener('fetch', e => {
  const r = e.request;
  if (r.method !== 'GET') return;
  const u = new URL(r.url);
  // só a lista pública e as fotos públicas ficam em cache; pedidos do autor (cabeçalho x-token) nunca
  const rede = u.pathname === '/api/contributos' || /^\/fotos\/\d+\.jpg$/.test(u.pathname);
  if (r.headers.has('x-token') || r.headers.has('x-admin')) return;
  if (rede) {
    e.respondWith(fetch(r).then(res => { if (res.status === 200) { const c = res.clone(); caches.open(V).then(async x => { await x.put(r, c); const ks = await x.keys(); if (ks.length > 300) await x.delete(ks[1]); }); } return res; }).catch(() => caches.match(r)));
  } else if (u.origin === location.origin) {
    e.respondWith(fetch(r).catch(() => caches.match(r)));
  }
});

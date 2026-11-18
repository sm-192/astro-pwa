'use strict';
// Preparado para publicação futura. O frontend NÃO registra este service worker.
const CACHE = 'astroberry-pwa-visual-v2';
const ROOT = '/pwa/';
const ASSETS = ['', 'index.html', 'style.css', 'app.js', 'battery.js', 'battery-ui.js', 'mosaic.js', 'mosaic-ui.js', 'desktop-ui.js', 'framing.js', 'profiles.js', 'profiles-ui.js', 'landscape.js', 'capture-sequence.js', 'capture-ui.js', 'atlas.js', 'atlas-ui.js', 'planetarium.js', 'planetarium-ui.js', 'data/planetarium-sky.js', 'vendor/d3.v3.min.js', 'data/atlas-catalog.js', 'data/d3-celestial-LICENSE.txt', 'manifest.json',
  'icons/icon.svg', 'images/demo-milkyway.jpg', 'fonts/Roboto-Regular.ttf'].map(path => ROOT + path);
const correctScope = new URL(self.registration.scope).pathname === ROOT;
self.addEventListener('install', event => {
  if (!correctScope) return;
  event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(ASSETS)));
});
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);
  if (!correctScope || event.request.method !== 'GET' || url.origin !== self.location.origin ||
      url.search || !ASSETS.includes(url.pathname)) return;
  event.respondWith(caches.open(CACHE).then(async cache => {
    const saved = await cache.match(event.request);
    return saved || fetch(event.request);
  }));
});
// Sem limpeza de caches, claim, skipWaiting, cache de API ou cache de outros apps.


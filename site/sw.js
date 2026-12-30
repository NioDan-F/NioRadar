'use strict';

// GitHub Pages shares an origin between projects. Keep both paths and cache names scoped.
const base = self.registration.scope;
const prefix = 'NioRadar:' + base + ':';
const version = prefix + '1';
const absolute = path => new URL(path, base).href;
const assets = new Set([
  './', 'index.html', 'app.webmanifest', 'style.css', 'mark.svg',
  'app-192.png', 'app-512.png', 'fonts/inter-400.woff2', 'fonts/inter-700.woff2',
  'radar.js', 'reader.js', 'daily.js', 'news.js',
].map(absolute));

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    // addAll is atomic. If installation fails, leave the last working version intact.
    const cache = await caches.open(version);
    await cache.addAll([...assets].map(url => new Request(url, {cache: 'reload'})));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter(k => k.startsWith(prefix) && k !== version)
      .map(k => caches.delete(k)));
    await self.clients.claim();
  })());
});

async function remember(key, response) {
  if (key === absolute('news.js')) {
    // Do not replace the offline edition with a captive portal or an incomplete file.
    const raw = await response.clone().text();
    if (!/^\s*const\s+news\s*=/.test(raw)) return;
    const edition = JSON.parse(raw.replace(/^\s*const\s+news\s*=\s*/, ''));
    if (!Number.isFinite(edition.updated) || !Array.isArray(edition.items) || !edition.items.length) return;
  }
  const cache = await caches.open(version);
  await cache.put(key, response);
}

self.addEventListener('fetch', event => {
  const request = event.request;
  if (request.method !== 'GET' || request.headers.has('range')) return;
  const url = new URL(request.url);
  const key = url.origin + url.pathname;
  if (!assets.has(key)) return;
  const refresh = key === absolute('news.js') && url.searchParams.has('v');
  if (url.search && !refresh && request.mode !== 'navigate') return;

  // The two paths serve the same document. Keep one current copy for offline links.
  const canonical = key === absolute('index.html') ? base : key;
  const live = fetch(request, {cache: 'no-store'});
  event.waitUntil(live.then(response => {
    if (response.status === 200 && !response.redirected) {
      return remember(canonical, response.clone());
    }
  }).catch(() => {})); // Cache quota errors must not prevent online reading.

  event.respondWith((async () => {
    const response = await live.catch(() => null);
    if (response && response.ok) return response;
    // A user-initiated refresh must never report a cached edition as fresh.
    if (!refresh) {
      const cache = await caches.open(version);
      const saved = await cache.match(canonical);
      if (saved) return saved;
    }
    return response || Response.error();
  })());
});

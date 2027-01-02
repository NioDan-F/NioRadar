'use strict';

// GitHub Pages shares an origin between projects. Keep both paths and cache names scoped.
const base = self.registration.scope;
const prefix = 'NioRadar:' + base + ':';
const version = prefix + '2';
const absolute = path => new URL(path, base).href;
const assets = new Set([
  './', 'index.html', 'app.webmanifest', 'style.css', 'mark.svg',
  'app-192.png', 'app-512.png', 'fonts/inter-400.woff2', 'fonts/inter-700.woff2',
  'radar.js', 'reader.js', 'personal.js', 'discover.js', 'daily.js', 'news.js',
].map(absolute));

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    // addAll is atomic. If installation fails, leave the last working version intact.
    const cache = await caches.open(version);
    const shell = [...assets].filter(url => url !== newsKey);
    const edition = await fetch(newsKey, {cache:'reload'}).catch(() => null);
    if (!(await chooseEdition(edition, false)).ok) throw new Error('No usable edition');
    await cache.addAll(shell.map(url => new Request(url, {cache: 'reload'})));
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

const newsKey = absolute('news.js');
let pendingEdition = Promise.resolve();

async function editionTime(response) {
  if (!response || response.status !== 200 || response.redirected) return 0;
  try {
    const raw = await response.clone().text();
    if (!/^\s*const\s+news\s*=/.test(raw)) return 0;
    const {updated, items} = JSON.parse(raw.replace(/^\s*const\s+news\s*=\s*/, ''));
    if (!Number.isSafeInteger(updated) || updated <= 0 || !Array.isArray(items) ||
        !items.length || !items.every(x => x.title && x.url && x.date <= updated &&
          Array.isArray(x.summary) && x.summary.length >= 3)) return 0;
    return updated;
  } catch { return 0; }
}

async function chooseEdition(response, refresh) {
  const incoming = await editionTime(response);
  try {
    const cache = await caches.open(version);
    const saved = await cache.match(newsKey);
    const current = await editionTime(saved);
    if (incoming && incoming >= current) {
      if (incoming > current) await cache.put(newsKey, response.clone());
      return response;
    }
    if (!refresh && current) return saved;
  } catch {
    if (incoming) return response;
  }
  return Response.error();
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
  if (key === newsKey) {
    // Fetch concurrently, serialize the comparison and write across all tabs.
    const result = live.catch(() => null).then(response => {
      const next = pendingEdition.then(() => chooseEdition(response, refresh));
      pendingEdition = next.catch(() => {});
      return next;
    });
    event.waitUntil(result.then(() => {}));
    event.respondWith(result);
    return;
  }
  event.waitUntil(live.then(response => {
    if (response.status === 200 && !response.redirected) {
      const copy = response.clone();
      return caches.open(version).then(cache => cache.put(canonical, copy));
    }
  }).catch(() => {})); // Cache quota errors must not prevent online reading.

  event.respondWith((async () => {
    const response = await live.catch(() => null);
    if (response && response.ok) return response;
    const cache = await caches.open(version);
    return await cache.match(canonical) || response || Response.error();
  })());
});

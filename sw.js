/* 一阶段考试复习 Service Worker — 由 scripts/build_site.py 自动生成，请勿手改 */
const VERSION = '6.6.6.6';
const BUILD_HASH = '5273cace';
const CACHE_PREFIX = 'stage1-review-';
const CACHE_NAME = CACHE_PREFIX + VERSION + '-' + BUILD_HASH;
const NAV_REVALIDATE_GAP_MS = 5 * 60 * 1000;
const NAV_STAMP_KEY = new URL('./__sw_navigation_stamp__', self.registration.scope).href;
const PRECACHE = [
  './index.html',
  './manifest.webmanifest',
  './icons/icon-192.png',
  './icons/icon-512.png',
  './icons/icon-maskable-192.png',
  './icons/icon-maskable-512.png',
  './icons/apple-touch-icon.png'
];

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    await cache.addAll(PRECACHE.map(path => new Request(new URL(path, self.registration.scope), { cache: 'reload' })));
    await cache.put(NAV_STAMP_KEY, new Response(String(Date.now())));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys
      .filter(key => key.startsWith(CACHE_PREFIX) && key !== CACHE_NAME)
      .map(key => caches.delete(key)));
    await self.clients.claim();
  })());
});

self.addEventListener('message', event => {
  if (event.data === 'SKIP_WAITING') self.skipWaiting();
});

self.addEventListener('fetch', event => {
  const req = event.request;
  if (req.method !== 'GET') return;

  let url;
  try { url = new URL(req.url); } catch (_) { return; }
  if (url.origin !== self.location.origin) return;
  if (url.pathname.includes('/sync/')) return;

  // 页面导航：缓存优先（stale-while-revalidate），先立即返回本地缓存，再在后台限频更新；
  // 没有缓存时才等待网络。这样弱网/断网下打开页面不用等 GitHub Pages 响应。
  if (req.mode === 'navigate') {
    const cachePromise = caches.open(CACHE_NAME);
    const cachedPromise = cachePromise.then(cache =>
      cache.match('./index.html').then(hit => hit || cache.match('./'))
    );
    const updatePromise = (async () => {
      const cache = await cachePromise;
      const cached = await cachedPromise;
      if (cached) {
        const stampResp = await cache.match(NAV_STAMP_KEY);
        const stamp = stampResp ? Number(await stampResp.text()) || 0 : 0;
        if (Date.now() - stamp < NAV_REVALIDATE_GAP_MS) return null;
      }
      try {
        const fresh = await fetch(req, { cache: 'no-store' });
        if (fresh && fresh.ok) {
          await cache.put('./index.html', fresh.clone());
          await cache.put(NAV_STAMP_KEY, new Response(String(Date.now())));
        }
        return fresh;
      } catch (_) {
        return null;
      }
    })();
    event.waitUntil(updatePromise.then(() => {}).catch(() => {}));
    event.respondWith((async () => {
      const cached = await cachedPromise;
      if (cached) return cached;
      const fresh = await updatePromise;
      if (fresh && fresh.ok) return fresh;
      return new Response('离线状态下暂时无法打开，请联网后再试。', {
        status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8' }
      });
    })());
    return;
  }

  // 同源静态资源（图标、manifest）：缓存优先，缓存未命中再走网络。
  event.respondWith((async () => {
    const cache = await caches.open(CACHE_NAME);
    const cached = await cache.match(req);
    if (cached) return cached;
    try {
      const fresh = await fetch(req);
      if (fresh && fresh.ok) cache.put(req, fresh.clone()).catch(() => {});
      return fresh;
    } catch (_) {
      return new Response('', { status: 504, statusText: 'Offline' });
    }
  })());
});

const SHELL_CACHE = 'shopping-list-shell-v1';
const ASSET_CACHE = 'shopping-list-assets-v1';
const PHOTO_CACHE = 'shopping-list-photos-v1';
const SHELL_KEY = new URL('/__offline_shopping_list_shell__', self.location.origin).href;
const CDN_HOSTS = new Set(['cdn.tailwindcss.com', 'cdn.jsdelivr.net']);
const PRELOAD_URLS = [
  { url: 'https://cdn.tailwindcss.com/3.4.17', mode: 'no-cors' },
  { url: 'https://cdn.jsdelivr.net/npm/alpinejs@3.15.12/dist/cdn.min.js', mode: 'cors' },
];

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(ASSET_CACHE);
    await Promise.allSettled(PRELOAD_URLS.map(async ({ url, mode }) => {
      const response = await fetch(url, { mode });
      if (response.ok || response.type === 'opaque') {
        await cache.put(url, response);
      }
    }));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const cacheNames = await caches.keys();
    await Promise.all(cacheNames
      .filter(name => name.startsWith('shopping-list-') && ![SHELL_CACHE, ASSET_CACHE, PHOTO_CACHE].includes(name))
      .map(name => caches.delete(name)));
    await self.clients.claim();
  })());
});

async function offlineShellResponse() {
  const cached = await caches.match(SHELL_KEY);
  if (cached) return cached;
  return new Response('The shopping list has not been saved for offline use yet. Reconnect and open it once before shopping.', {
    status: 503,
    headers: { 'Content-Type': 'text/plain; charset=utf-8' },
  });
}

async function handleShellRequest(request) {
  let response;
  try {
    response = await fetch(request);
  } catch (error) {
    return offlineShellResponse();
  }

  const responseUrl = new URL(response.url);
  if (response.ok && responseUrl.origin === self.location.origin && responseUrl.pathname === '/') {
    const cache = await caches.open(SHELL_CACHE);
    await cache.put(SHELL_KEY, response.clone());
    return response;
  }
  if (response.status >= 500) return offlineShellResponse();
  return response;
}

async function handleAssetRequest(request) {
  const cache = await caches.open(ASSET_CACHE);
  const cached = await cache.match(request);
  if (cached) {
    return cached;
  }

  try {
    const response = await fetch(request);
    if (response.ok || response.type === 'opaque') {
      await cache.put(request, response.clone());
    }
    return response;
  } catch (error) {
    return new Response('', { status: 503, statusText: 'Offline asset unavailable' });
  }
}

function photoCacheKeys(url) {
  const thumb = new URL(url.pathname, url.origin);
  thumb.searchParams.set('size', 'thumb');
  const full = new URL(url.pathname, url.origin).href;
  return url.searchParams.get('size') === 'thumb' ? [thumb.href, full] : [full, thumb.href];
}

// Photo IDs are immutable, so a cached copy is always current. Offline, fall back to the other size.
async function handlePhotoRequest(request, url) {
  const cache = await caches.open(PHOTO_CACHE);
  const [exactKey, fallbackKey] = photoCacheKeys(url);
  const cached = await cache.match(exactKey, { ignoreVary: true });
  if (cached) return cached;
  try {
    const response = await fetch(request);
    if (response.ok && response.headers.get('content-type')?.startsWith('image/')) {
      await cache.put(exactKey, response.clone());
    }
    return response;
  } catch (error) {
    const fallback = await cache.match(fallbackKey, { ignoreVary: true });
    return fallback || new Response('', { status: 503, statusText: 'Offline photo unavailable' });
  }
}

self.addEventListener('fetch', (event) => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method === 'POST' && url.origin === self.location.origin && url.pathname === '/logout') {
    event.respondWith(fetch(request).then(async response => {
      const responsePath = response.redirected ? new URL(response.url).pathname : '';
      if ((response.status >= 300 && response.status < 400) || responsePath === '/login') {
        await caches.delete(SHELL_CACHE);
        await caches.delete(PHOTO_CACHE);
      }
      return response;
    }));
    return;
  }

  if (request.method !== 'GET') {
    return;
  }

  if (url.origin === self.location.origin && url.pathname === '/' &&
      (request.mode === 'navigate' || request.headers.get('accept')?.includes('text/html'))) {
    event.respondWith(handleShellRequest(request));
    return;
  }

  if (url.origin === self.location.origin && url.pathname.startsWith('/api/photos/')) {
    event.respondWith(handlePhotoRequest(request, url));
    return;
  }

  const isCdnAsset = CDN_HOSTS.has(url.hostname) && request.destination === 'script';
  const isLocalAsset = url.origin === self.location.origin &&
    ['script', 'style', 'font'].includes(request.destination);
  if (isCdnAsset || isLocalAsset) {
    event.respondWith(handleAssetRequest(request));
  }
});

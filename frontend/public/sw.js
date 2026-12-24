/* Atlas service worker — app shell, fonts, Pyodide and static assets cached for genuine offline reopening.
 * API calls are never cached as fake responses; HoldMyHand offline lessons live in IndexedDB.
 */
const SHELL_CACHE = 'atlas-shell-v3'
const SHELL_URLS = ['/', '/index.html', '/atlas-icon-v2.png', '/atlas-logo.png', '/pyodide-worker.js']

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(SHELL_CACHE)
    await Promise.allSettled(SHELL_URLS.map(async (url) => {
      try { const res = await fetch(url, { cache: 'no-store' }); if (res.ok) await cache.put(url, res.clone()) } catch {}
    }))
    await self.skipWaiting()
  })())
})

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys()
    await Promise.all(keys.filter(k => k.startsWith('atlas-shell-') && k !== SHELL_CACHE).map(k => caches.delete(k)))
    await self.clients.claim()
  })())
})

self.addEventListener('fetch', (event) => {
  const req = event.request
  if (req.method !== 'GET') return
  const url = new URL(req.url)
  if (url.origin !== self.location.origin) return
  if (url.pathname.startsWith('/api/')) return

  // Navigation: network first, fall back to cached index.html so the SPA opens with the server unreachable.
  if (req.mode === 'navigate') {
    event.respondWith((async () => {
      try {
        const res = await fetch(req)
        const cache = await caches.open(SHELL_CACHE)
        if (res.ok) {
          cache.put('/index.html', res.clone()).catch(() => {})
          if (url.pathname === '/') cache.put('/', res.clone()).catch(() => {})
        }
        return res
      } catch {
        const cache = await caches.open(SHELL_CACHE)
        return (await cache.match('/index.html', { ignoreVary: true })) || (await cache.match('/', { ignoreVary: true })) || new Response('<h1>Atlas is offline</h1><p>Open a downloaded lesson once online before going offline.</p>', { status: 503, headers: { 'Content-Type': 'text/html' } })
      }
    })())
    return
  }

  // Static assets: cache-first, then network + cache (hashed assets, fonts, Pyodide runtime).
  event.respondWith((async () => {
    const cache = await caches.open(SHELL_CACHE)
    const cached = await cache.match(req, { ignoreVary: true })
    if (cached) return cached
    try {
      const res = await fetch(req)
      if (res && res.ok && (url.pathname.startsWith('/assets/') || url.pathname.startsWith('/fonts/') || url.pathname.startsWith('/pyodide/') || url.pathname === '/pyodide-worker.js' || /\.(png|svg|woff2?|otf|css|js|mjs|wasm|zip|json)$/.test(url.pathname))) {
        cache.put(req, res.clone()).catch(() => {})
      }
      return res
    } catch (err) {
      return cached || Response.error()
    }
  })())
})

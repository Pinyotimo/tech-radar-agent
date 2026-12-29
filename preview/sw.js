/* TechWatch Daily service worker: makes the site installable and keeps the last edition readable offline.
   - Pages and data (index.html, data/*.json): network first, saved copy when offline.
   - Built assets (assets/*, fonts, icons): cache first; their names change with every build.
   - Anything on another site (live prices) is left alone: it always goes to the network. */
const VERSION = "tw-v1";
const SHELL = ["./", "index.html", "site.webmanifest", "favicon.svg", "icon-192.png", "data/archive.json"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k)))).then(() => self.clients.claim()),
  );
});

async function networkFirst(req) {
  const cache = await caches.open(VERSION);
  try {
    const res = await fetch(req);
    if (res.ok) cache.put(req, res.clone());
    return res;
  } catch (err) {
    const hit = (await cache.match(req, { ignoreSearch: true })) || (req.mode === "navigate" ? await cache.match("index.html") : undefined);
    if (hit) return hit;
    throw err;
  }
}

async function cacheFirst(req) {
  const cache = await caches.open(VERSION);
  const hit = await cache.match(req);
  if (hit) return hit;
  const res = await fetch(req);
  if (res.ok) cache.put(req, res.clone());
  return res;
}

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (req.mode === "navigate" || url.pathname.endsWith(".html") || url.pathname.includes("/data/")) {
    e.respondWith(networkFirst(req));
  } else if (/\/assets\/|\.(png|svg|woff2|webmanifest)$/.test(url.pathname)) {
    e.respondWith(cacheFirst(req));
  }
});

/* The page asks for the newest edition to be saved so it opens offline. */
self.addEventListener("message", (e) => {
  const urls = (e.data && e.data.type === "save" && Array.isArray(e.data.urls)) ? e.data.urls : [];
  const safe = urls.filter((u) => typeof u === "string" && new URL(u, self.location.href).origin === self.location.origin);
  if (safe.length) e.waitUntil(caches.open(VERSION).then((c) => c.addAll(safe)).catch(() => {}));
});

/* Price alerts raised while the page is in the background show through here on some phones. */
self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({ type: "window" }).then((cs) => (cs[0] ? cs[0].focus() : self.clients.openWindow("./#/stocks"))));
});

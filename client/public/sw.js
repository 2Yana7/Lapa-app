// sw.js — service worker веб-версии (PWA): установка на экран «Домой» и
// запуск без сети. Сборка с хэшами в именах не меняется — её берём из кэша;
// страницу — из сети, а без сети отдаём сохранённую оболочку. Запросы к /api
// не кэшируются: данные питомца всегда свежие
const CACHE = "petcare-shell-dev";
const SHELL = ["/", "/manifest.webmanifest", "/icons/icon-192.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith("petcare-shell-") && k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== self.location.origin) return;
  if (/^\/(api|admin|static)(\/|$)/.test(url.pathname)) return;

  if (url.pathname.startsWith("/_expo/static/") || url.pathname.startsWith("/assets/")) {
    e.respondWith(
      caches.match(e.request).then(
        (hit) =>
          hit ||
          fetch(e.request).then((res) => {
            if (res.ok) {
              const copy = res.clone();
              e.waitUntil(caches.open(CACHE).then((c) => c.put(e.request, copy)));
            }
            return res;
          }),
      ),
    );
    return;
  }

  if (e.request.mode === "navigate") {
    e.respondWith(
      fetch(e.request)
        .then((res) => {
          if (res.ok && res.headers.get("content-type")?.includes("text/html")) {
            const copy = res.clone();
            e.waitUntil(caches.open(CACHE).then((c) => c.put("/", copy)));
          }
          return res;
        })
        .catch(() => caches.match("/")),
    );
  }
});

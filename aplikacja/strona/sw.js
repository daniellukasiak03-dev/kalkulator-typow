// Kalkulator typów jako aplikacja na telefonie. Nic nie jest liczone na telefonie: obliczenia robi komputer w domu.
// Zapamiętywana jest tylko sama strona (wygląd), żeby aplikacja otwierała się także wtedy, gdy komputer jest nieosiągalny
// i mogła to powiedzieć wprost. Dane (adresy /api/) zawsze idą z sieci.
const PAMIEC = "kalkulator-2";
const STRONA = ["./", "styl.css", "app.js", "tryb.js", "manifest.webmanifest", "ikona-192.png"];
self.addEventListener("install", e => e.waitUntil(caches.open(PAMIEC).then(c => c.addAll(STRONA)).then(() => self.skipWaiting())));
self.addEventListener("activate", e => e.waitUntil(
  caches.keys().then(k => Promise.all(k.filter(x => x !== PAMIEC).map(x => caches.delete(x)))).then(() => self.clients.claim())));
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin || u.pathname.includes("/api/") || u.pathname.includes("/dane/")) return;
  e.respondWith(fetch(e.request).then(r => {          // najpierw sieć (zawsze świeża wersja), pamięć tylko gdy sieci brak
    if (r.ok) { const kopia = r.clone(); caches.open(PAMIEC).then(c => c.put(e.request, kopia)); }
    return r;
  }).catch(() => caches.match(e.request, {ignoreSearch: true})));
});

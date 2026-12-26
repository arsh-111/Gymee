/*
 * Offline copies for people's training (EXL-7, USR-12): once loaded, the plan, the
 * workout screen and the exercises open without internet. Three caches:
 *  - built files and member pages (no personal data: pages fill in on the phone);
 *  - the approved exercise library and its still pictures, the same for everyone (the 3D
 *    body goes with the built files: its name changes when it does);
 *  - the person's own training answers from the API, deleted on sign-out.
 * Workouts logged offline wait in IndexedDB (the app's outbox), never here.
 */
const STATIC = "gymee-app-v1";
const LIBRARY = "gymee-library-v1";
const PERSONAL = "gymee-personal-v1";
const MEMBER_PAGES = ["/home", "/plan", "/workout", "/exercises", "/progress"];

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

function networkFirst(request, cacheName) {
  return fetch(request)
    .then((response) => {
      if (response.ok) {
        const copy = response.clone();
        void caches.open(cacheName).then((cache) => cache.put(request, copy));
      }
      return response;
    })
    .catch(() => caches.match(request, { cacheName }).then((hit) => hit || Response.error()));
}

function isMemberPage(pathname) {
  return MEMBER_PAGES.some((page) => pathname === page || pathname.startsWith(`${page}/`));
}

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return;
  const path = url.pathname;
  if (path.startsWith("/api/v1/exercises")) {
    event.respondWith(networkFirst(request, LIBRARY));
  } else if (path === "/api/v1/me" || path.startsWith("/api/v1/training/")) {
    event.respondWith(networkFirst(request, PERSONAL));
  } else if (path.startsWith("/api/")) {
    return; // Everything else always goes to the server.
  } else if (path.startsWith("/exercise-stills/")) {
    event.respondWith(networkFirst(request, LIBRARY));
  } else if (request.mode === "navigate" && isMemberPage(path)) {
    event.respondWith(networkFirst(request, STATIC));
  } else if (path.startsWith("/_next/static/") || path.startsWith("/anatomy/")) {
    // Built files and the 3D body have the content hash in their name, so a saved copy
    // is always right.
    event.respondWith(
      caches.match(request).then((hit) => hit || networkFirst(request, STATIC)),
    );
  }
});

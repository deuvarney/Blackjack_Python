// The service worker: lets the game open and play with no connection after one visit.
// tools/build_web.py fills in VERSION and SHELL_FILES. It is a new version, and so is offered
// to players as an update, whenever any file of the game changes.
const VERSION = "1f34196f7ed9";
const SHELL_FILES = ["./", "src.tar.gz", "favicon.png", "apple-touch-icon.png", "manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-maskable-512.png"];
const SHELL = `blackjack-shell-${VERSION}`; // The page and the game, replaced on every update.
const RUNTIME = "blackjack-runtime"; // pygbag's Python and pygame, which its address versions.
const RUNTIME_HOST = "pygame-web.github.io";

self.addEventListener("install", (event) => {
  // Not skipping the wait: the page offers the update when the player is ready for it.
  event.waitUntil(caches.open(SHELL).then((cache) => cache.addAll(SHELL_FILES)));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      for (const name of await caches.keys()) {
        if (name.startsWith("blackjack-shell-") && name !== SHELL) await caches.delete(name);
      }
      await self.clients.claim();
    })(),
  );
});

self.addEventListener("message", (event) => {
  const message = event.data || {};
  if (message === "skip-waiting") {
    self.skipWaiting();
  } else if (message.type === "remember") {
    // The page lists what it has loaded, so the runtime is kept even though it arrived before
    // this worker was in charge of the page.
    event.waitUntil(remember(message.urls).then((count) => reply(event, count)));
  }
});

async function remember(urls) {
  const cache = await caches.open(RUNTIME);
  let kept = 0;
  for (const url of urls) {
    if (new URL(url).hostname !== RUNTIME_HOST) continue;
    if (!(await cache.match(url))) {
      try {
        await cache.add(url);
      } catch (error) {
        continue; // Not kept this time; it will be next time.
      }
    }
    kept += 1;
  }
  return kept;
}

async function reply(event, kept) {
  const page = event.source;
  if (page) page.postMessage({ type: "remembered", kept });
}

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET" || request.headers.has("range")) return;
  const url = new URL(request.url);
  if (url.origin === self.location.origin) {
    // ignoreSearch: the address of a developer-mode page carries ?seed=... or ?cards=...
    event.respondWith(
      caches
        .open(SHELL)
        .then((cache) => cache.match(request, { ignoreSearch: true }))
        .then((found) => found || fetch(request)),
    );
  } else if (url.hostname === RUNTIME_HOST) {
    event.respondWith(runtime(request));
  }
});

async function runtime(request) {
  const cache = await caches.open(RUNTIME);
  const found = await cache.match(request);
  if (found) return found;
  const response = await fetch(request);
  if (response.ok || response.type === "opaque") await cache.put(request, response.clone());
  return response;
}

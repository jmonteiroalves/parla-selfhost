/* Service worker do Parla: deixa o app instalável e guarda só o "casco" visual.
   Nenhuma página com dados financeiros é armazenada em cache. */

const VERSAO = "parla-casco-v1";
const CASCO = [
  "/static/painel.css",
  "/static/painel.js",
  "/static/icon-192.png",
  "/static/icon-512.png",
  "/static/apple-touch-icon.png",
  "/manifest.webmanifest",
];

self.addEventListener("install", (evento) => {
  evento.waitUntil(
    caches
      .open(VERSAO)
      .then((cache) => Promise.allSettled(CASCO.map((url) => cache.add(url))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (evento) => {
  evento.waitUntil(
    caches
      .keys()
      .then((chaves) =>
        Promise.all(chaves.filter((chave) => chave !== VERSAO).map((chave) => caches.delete(chave)))
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (evento) => {
  const requisicao = evento.request;

  if (requisicao.method !== "GET") {
    return;
  }

  const url = new URL(requisicao.url);
  if (url.origin !== self.location.origin) {
    return;
  }

  // Páginas nunca vêm do cache: o resumo precisa ser sempre atual e privado.
  if (requisicao.mode === "navigate") {
    return;
  }

  if (!url.pathname.startsWith("/static/")) {
    return;
  }

  evento.respondWith(
    caches.open(VERSAO).then((cache) =>
      cache.match(requisicao).then((guardado) => {
        const rede = fetch(requisicao)
          .then((resposta) => {
            if (resposta.ok) {
              cache.put(requisicao, resposta.clone());
            }
            return resposta;
          })
          .catch(() => guardado);
        return guardado || rede;
      })
    )
  );
});

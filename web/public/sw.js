/*
 * Service worker de Jarvis : une seule mission, ne jamais laisser un écran vide quand le PC
 * est éteint. Les pages viennent toujours du réseau (rien de Jarvis n'est mis en cache, pas
 * de risque de page périmée) ; si le serveur ne répond pas, la page « Jarvis est éteint »
 * (hors-ligne.html) s'affiche à la place, avec une note à écrire et un minuteur de
 * concentration : notes et séances partiront plus tard.
 */
var CACHE = "jarvis-hors-ligne-v4";
var FICHIERS = ["/hors-ligne.html", "/notes-en-attente.js", "/seances-en-attente.js", "/icones/icone-192.png"];

self.addEventListener("install", function (e) {
  e.waitUntil(
    caches
      .open(CACHE)
      .then(function (c) {
        return c.addAll(FICHIERS);
      })
      .then(function () {
        return self.skipWaiting();
      }),
  );
});

self.addEventListener("activate", function (e) {
  e.waitUntil(
    caches
      .keys()
      .then(function (cles) {
        return Promise.all(
          cles
            .filter(function (k) {
              return k !== CACHE;
            })
            .map(function (k) {
              return caches.delete(k);
            }),
        );
      })
      .then(function () {
        return self.clients.claim();
      }),
  );
});

self.addEventListener("fetch", function (e) {
  var req = e.request;
  if (req.method !== "GET") return;
  if (req.mode === "navigate") {
    e.respondWith(
      fetch(req).catch(function () {
        return caches.match("/hors-ligne.html");
      }),
    );
    return;
  }
  // Fichiers de la page hors ligne : réseau d'abord, copie gardée sinon.
  var chemin = new URL(req.url).pathname;
  if (FICHIERS.indexOf(chemin) !== -1) {
    e.respondWith(
      fetch(req).catch(function () {
        return caches.match(chemin);
      }),
    );
  }
});

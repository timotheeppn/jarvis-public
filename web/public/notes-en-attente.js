/*
 * Notes écrites quand Jarvis ne répond pas (PC éteint) : gardées dans ce navigateur
 * (localStorage), puis envoyées à la note du jour dès que Jarvis répond à nouveau.
 * Chargé par la page hors ligne (hors-ligne.html, servie par sw.js) et par l'app (layout.tsx).
 * Une note garde son jour et son heure d'écriture : elle part dans la note de ce jour-là.
 */
(function () {
  var CLE = "jarvis:notes-en-attente";
  var envoiEnCours = false;

  function lire() {
    try {
      var l = JSON.parse(localStorage.getItem(CLE) || "[]");
      return Array.isArray(l) ? l : [];
    } catch (e) {
      return [];
    }
  }
  function ecrire(l) {
    localStorage.setItem(CLE, JSON.stringify(l));
  }
  function deux(n) {
    return (n < 10 ? "0" : "") + n;
  }
  function source() {
    if (!matchMedia("(pointer: coarse)").matches) return "pc";
    return innerWidth < 768 ? "telephone" : "tablette";
  }

  function ajouter(texte) {
    texte = (texte || "").trim();
    if (!texte) return false;
    var d = new Date();
    var jour = d.getFullYear() + "-" + deux(d.getMonth() + 1) + "-" + deux(d.getDate());
    var l = lire();
    l.push({
      id: d.getTime() + "-" + Math.random().toString(36).slice(2, 8),
      texte: texte,
      date: jour,
      ecrit_le: jour + "T" + deux(d.getHours()) + ":" + deux(d.getMinutes()),
      source: source(),
    });
    ecrire(l);
    return true;
  }

  function retirer(id) {
    ecrire(
      lire().filter(function (n) {
        return n.id !== id;
      }),
    );
  }

  /* Envoie les notes une par une, dans l'ordre ; s'arrête à la première qui ne passe pas
   * (Jarvis encore éteint). Une note refusée par l'API (4xx : texte invalide) est retirée pour
   * ne pas bloquer les suivantes. Résout le nombre de notes envoyées. */
  function envoyer() {
    if (envoiEnCours) return Promise.resolve(0);
    envoiEnCours = true;
    var envoyees = 0;
    function suivante() {
      var n = lire()[0];
      if (!n) return Promise.resolve(envoyees);
      return fetch("/api/jarvis/cerveau/notes", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ texte: n.texte, date: n.date, ecrit_le: n.ecrit_le, source: n.source }),
      }).then(function (r) {
        if (r.ok) {
          envoyees++;
          retirer(n.id);
          return suivante();
        }
        if (r.status >= 400 && r.status < 500 && r.status !== 404 && r.status !== 408 && r.status !== 429) {
          retirer(n.id);
          return suivante();
        }
        return envoyees;
      });
    }
    return suivante()
      .catch(function () {
        return envoyees;
      })
      .then(function (n) {
        envoiEnCours = false;
        return n;
      });
  }

  window.jarvisNotesEnAttente = { lire: lire, ajouter: ajouter, retirer: retirer, envoyer: envoyer };
})();

/*
 * Séances de concentration chronométrées quand Jarvis ne répond pas (PC éteint) : gardées dans
 * ce navigateur (localStorage), puis envoyées dès que Jarvis répond à nouveau.
 * Chargé par la page hors ligne (hors-ligne.html, servie par sw.js) et par l'app (layout.tsx).
 * Une séance garde sa vraie heure de début : Jarvis la range à ce jour-là, et ignore un renvoi
 * de la même séance (même début, même durée), ce qui permet de réessayer sans risque.
 */
(function () {
  var CLE = "jarvis:seances-en-attente";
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
  /* Heure locale de l'appareil, sans fuseau (AAAA-MM-JJTHH:MM:SS), comme Jarvis la compte. */
  function heureLocale(ms) {
    var d = new Date(ms);
    return (
      d.getFullYear() + "-" + deux(d.getMonth() + 1) + "-" + deux(d.getDate()) +
      "T" + deux(d.getHours()) + ":" + deux(d.getMinutes()) + ":" + deux(d.getSeconds())
    );
  }

  /* Garde une séance ; rien sous une minute. Renvoie true si elle est gardée. */
  function ajouter(debutMs, minutes, domaine) {
    minutes = Math.min(720, Math.floor(minutes));
    if (!(minutes >= 1)) return false;
    var l = lire();
    l.push({
      id: debutMs + "-" + Math.random().toString(36).slice(2, 8),
      debut: heureLocale(debutMs),
      minutes: minutes,
      domaine: domaine || null,
    });
    ecrire(l);
    return true;
  }

  function retirer(id) {
    ecrire(
      lire().filter(function (s) {
        return s.id !== id;
      }),
    );
  }

  /* Envoie les séances une par une ; s'arrête à la première qui ne passe pas (Jarvis encore
   * éteint, relais indisponible). Une séance enregistrée (2xx, renvoi compris) ou refusée pour
   * de bon (422 : durée, date) est retirée. Résout le nombre de séances envoyées. */
  function envoyer() {
    if (envoiEnCours) return Promise.resolve(0);
    envoiEnCours = true;
    var envoyees = 0;
    function suivante() {
      var s = lire()[0];
      if (!s) return Promise.resolve(envoyees);
      return fetch("/api/jarvis/concentration/ajouter", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ minutes: s.minutes, domaine: s.domaine, debut: s.debut }),
      }).then(function (r) {
        if (r.ok || r.status === 422) {
          if (r.ok) envoyees++;
          retirer(s.id);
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

  window.jarvisSeancesEnAttente = { lire: lire, ajouter: ajouter, retirer: retirer, envoyer: envoyer };
})();

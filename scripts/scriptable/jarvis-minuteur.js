// Jarvis Minuteur : séances de concentration (Pomodoro ou chrono libre) depuis l'iPhone, avec
// une vraie alerte de fin même téléphone verrouillé, et un widget au compte à rebours.
// Installation et limites : docs/minuteur.md.
//
// - Interface plein écran (cadran, pause, reprise, plein écran noir, bruit blanc), affichée tout
//   de suite : le réseau passe après, en arrière-plan.
// - Marche sans réseau : chaque séance finie est gardée sur l'iPhone, puis envoyée à Jarvis dès
//   qu'il répond (ouverture du minuteur ou rafraîchissement du widget). Un renvoi de la même
//   séance n'est jamais compté deux fois (Jarvis reconnaît son heure de début).
// - « Dis Siri, Jarvis Minuteur » lance un Pomodoro, ou arrête celui en cours.
// - Aucun jeton ici : le script passe par le relais web de Jarvis, joignable seulement dans ton
//   réseau Tailscale. Pour une écriture, le relais exige l'en-tête Origin de Jarvis : on l'envoie.

// ⬇︎ Adresse de Jarvis dans Tailscale (celle que tu ouvres dans Safari), sans « / » final.
const JARVIS = "https://TON-PC.TON-TAILNET.ts.net";

const DOMAINES = [
  ["ecole", "École"],
  ["pilote", "Pilote"],
  ["projet-perso", "Projet perso"],
  ["sport", "Sport"],
  ["autre", "Autre"],
];
const DUREES = [25, 50, 90]; // minutes proposées pour le Pomodoro
const REPOS_MIN = 5; // pause entre deux Pomodoros
const FICHIER = "jarvis-minuteur.json";
const ALERTE_ID = "jarvis-minuteur";
const RESEAU_S = 4; // délai réseau : PC éteint, on n'attend pas

// ---------------------------------------------------------------------------------------------
// Logique pure, sans Scriptable (testée par web/lib/scriptableMinuteur.test.ts).
// État : { active: {debutMs, mode, minutes, domaine, pauseDepuisMs, pauseCumulMs} | null,
//          repos: {finMs} | null, derniere: {minutes, domaine, finiMs} | null,
//          attente: [{debutMs, minutes, domaine}], domaine, duree, mode }
// ---------------------------------------------------------------------------------------------

function etatVide() {
  return { active: null, repos: null, derniere: null, attente: [], domaine: "ecole", duree: 25, mode: "pomodoro" };
}

function lireEtat(texte) {
  try {
    const e = JSON.parse(texte);
    const etat = { ...etatVide(), ...e, attente: Array.isArray(e.attente) ? e.attente : [] };
    if (e.pause && !e.repos) etat.repos = e.pause; // ancien nom (première version)
    delete etat.pause;
    return etat;
  } catch (_) {
    return etatVide();
  }
}

function demarrer(etat, maintenantMs, mode, minutes, domaine) {
  return {
    ...etat,
    repos: null,
    derniere: null,
    domaine,
    mode,
    duree: mode === "pomodoro" ? minutes : etat.duree,
    active: {
      debutMs: maintenantMs,
      mode,
      minutes: mode === "pomodoro" ? minutes : null,
      domaine,
      pauseDepuisMs: null,
      pauseCumulMs: 0,
    },
  };
}

/** Temps de travail effectif (ms), pauses retirées. */
function ecouleMs(a, maintenantMs) {
  const pauseEnCours = a.pauseDepuisMs ? maintenantMs - a.pauseDepuisMs : 0;
  return Math.max(0, maintenantMs - a.debutMs - (a.pauseCumulMs || 0) - pauseEnCours);
}

/** Fin prévue d'un Pomodoro qui tourne (ms) ; null en chrono libre ou en pause. */
function finPrevue(a) {
  if (!a || a.mode !== "pomodoro" || a.pauseDepuisMs) return null;
  return a.debutMs + (a.pauseCumulMs || 0) + a.minutes * 60000;
}

/** Temps restant d'un Pomodoro (ms), pause comprise ; null en chrono libre. */
function resteMs(a, maintenantMs) {
  if (!a || a.mode !== "pomodoro") return null;
  return Math.max(0, a.minutes * 60000 - ecouleMs(a, maintenantMs));
}

/** Le Pomodoro a sonné : la séance doit être enregistrée sans attendre qu'on touche. */
function aSonne(etat, maintenantMs) {
  const a = etat.active;
  return !!a && a.mode === "pomodoro" && !a.pauseDepuisMs && resteMs(a, maintenantMs) === 0;
}

function mettreEnPause(etat, maintenantMs) {
  const a = etat.active;
  if (!a || a.pauseDepuisMs) return etat;
  return { ...etat, active: { ...a, pauseDepuisMs: maintenantMs } };
}

function reprendre(etat, maintenantMs) {
  const a = etat.active;
  if (!a || !a.pauseDepuisMs) return etat;
  const cumul = (a.pauseCumulMs || 0) + (maintenantMs - a.pauseDepuisMs);
  return { ...etat, active: { ...a, pauseDepuisMs: null, pauseCumulMs: cumul } };
}

/** Arrête la séance : { etat, seance } ; seance est null sous une minute de travail. */
function terminer(etat, maintenantMs) {
  const a = etat.active;
  if (!a) return { etat, seance: null };
  const plafond = a.mode === "pomodoro" ? a.minutes * 60000 : Infinity;
  const minutes = Math.min(720, Math.floor(Math.min(ecouleMs(a, maintenantMs), plafond) / 60000));
  const seance = minutes >= 1 ? { debutMs: a.debutMs, minutes, domaine: a.domaine } : null;
  return {
    etat: {
      ...etat,
      active: null,
      derniere: { minutes, domaine: a.domaine, finiMs: maintenantMs },
      attente: seance ? [...etat.attente, seance] : etat.attente,
    },
    seance,
  };
}

function annuler(etat) {
  return { ...etat, active: null, repos: null, derniere: null };
}

function commencerRepos(etat, maintenantMs) {
  return { ...etat, derniere: null, repos: { finMs: maintenantMs + REPOS_MIN * 60000 } };
}

/** Heure locale de l'iPhone, sans fuseau (AAAA-MM-JJTHH:MM:SS), comme Jarvis la compte. */
function heureLocale(ms) {
  const d = new Date(ms);
  const p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
}

/** Corps envoyé à POST /concentration/ajouter. */
function corpsSeance(seance) {
  return { minutes: seance.minutes, domaine: seance.domaine, debut: heureLocale(seance.debutMs) };
}

/** Que faire d'une séance après un envoi : "garder" (réessayer plus tard) ou "retirer". */
function apresEnvoi(statut) {
  if (statut >= 200 && statut < 300) return "retirer"; // enregistrée (ou déjà là)
  if (statut === 422) return "retirer"; // refusée pour de bon (durée, date) : inutile d'insister
  return "garder"; // réseau, PC éteint, relais (403/404), erreur serveur
}

/** Retire de la file les séances envoyées (par heure de début) : la file a pu bouger entre-temps. */
function sansEnvoyees(etat, envoyees) {
  return { ...etat, attente: etat.attente.filter((s) => !envoyees.includes(s.debutMs)) };
}

function minutesDuJour(etat, maintenantMs) {
  const jour = heureLocale(maintenantMs).slice(0, 10);
  return etat.attente.filter((s) => heureLocale(s.debutMs).slice(0, 10) === jour).reduce((t, s) => t + s.minutes, 0);
}

function duree(minutes) {
  const m = Math.round(minutes);
  if (m < 60) return `${m} min`;
  return `${Math.floor(m / 60)} h${m % 60 ? ` ${String(m % 60).padStart(2, "0")}` : ""}`;
}

function nomDomaine(code) {
  const d = DOMAINES.find(([c]) => c === code);
  return d ? d[1] : "Sans domaine";
}

/** « 15:26 » */
function heureCourte(ms) {
  return heureLocale(ms).slice(11, 16);
}

// ---------------------------------------------------------------------------------------------
// Scriptable : fichier, réseau, alertes.
// ---------------------------------------------------------------------------------------------

const fm = typeof FileManager !== "undefined" ? FileManager.local() : null;
const chemin = fm ? fm.joinPath(fm.documentsDirectory(), FICHIER) : null;

function charger() {
  return fm.fileExists(chemin) ? lireEtat(fm.readString(chemin)) : etatVide();
}

function sauver(etat) {
  fm.writeString(chemin, JSON.stringify(etat));
}

function requete(chemin_, methode, corps) {
  const r = new Request(`${JARVIS}/api/jarvis/${chemin_}`);
  r.method = methode;
  r.timeoutInterval = RESEAU_S;
  r.headers = { "Content-Type": "application/json", Origin: JARVIS };
  if (corps !== undefined) r.body = JSON.stringify(corps);
  return r;
}

/** Envoie la file ; s'arrête à la première panne. Renvoie les débuts envoyés et si Jarvis répond. */
async function envoyer(attente) {
  const envoyees = [];
  for (const s of attente) {
    try {
      const r = requete("concentration/ajouter", "POST", corpsSeance(s));
      await r.loadJSON();
      if (apresEnvoi(r.response.statusCode) === "garder") return { envoyees, enLigne: false };
      envoyees.push(s.debutMs);
    } catch (_) {
      return { envoyees, enLigne: false };
    }
  }
  return { envoyees, enLigne: true };
}

/** Minutes déjà enregistrées par Jarvis aujourd'hui ; null si Jarvis ne répond pas. */
async function totalJarvis() {
  try {
    const r = requete(`concentration?date=${heureLocale(Date.now()).slice(0, 10)}`, "GET");
    const json = await r.loadJSON();
    return r.response.statusCode < 300 ? json.total_min || 0 : null;
  } catch (_) {
    return null;
  }
}

/** Envoie la file puis lit le total du jour : { envoyees, total, enLigne }. */
async function synchroniser(etat) {
  const { envoyees, enLigne } = await envoyer(etat.attente);
  const total = enLigne ? await totalJarvis() : null;
  return { envoyees, total, enLigne: enLigne && total !== null };
}

function lienScript() {
  return `scriptable:///run/${encodeURIComponent(Script.name())}`;
}

function programmerAlerte(titre, corps, finMs) {
  Notification.removePending([ALERTE_ID]);
  const n = new Notification();
  n.identifier = ALERTE_ID;
  n.title = titre;
  n.body = corps;
  n.sound = "alert";
  n.openURL = lienScript();
  n.setTriggerDate(new Date(finMs));
  n.schedule();
}

function alerteFinSeance(etat) {
  const fin = finPrevue(etat.active);
  if (fin === null) return Notification.removePending([ALERTE_ID]);
  programmerAlerte(
    "Séance terminée",
    `${duree(etat.active.minutes)} de concentration (${nomDomaine(etat.active.domaine)}). Touche pour faire une pause.`,
    fin,
  );
}

/** Applique une action de l'interface (ou de Siri) ; renvoie le nouvel état. */
function agir(etat, action, maintenantMs) {
  switch (action.type) {
    case "reglages": {
      const domaine = DOMAINES.some(([c]) => c === action.domaine) ? action.domaine : etat.domaine;
      const duree_ = DUREES.includes(action.duree) ? action.duree : etat.duree;
      const mode = action.mode === "chrono" ? "chrono" : action.mode === "pomodoro" ? "pomodoro" : etat.mode;
      return { ...etat, domaine, duree: duree_, mode, derniere: null };
    }
    case "demarrer": {
      const e = demarrer(etat, maintenantMs, etat.mode, etat.duree, etat.domaine);
      alerteFinSeance(e);
      return e;
    }
    case "pause":
      Notification.removePending([ALERTE_ID]);
      return mettreEnPause(etat, maintenantMs);
    case "reprendre": {
      const e = reprendre(etat, maintenantMs);
      alerteFinSeance(e);
      return e;
    }
    case "terminer":
      Notification.removePending([ALERTE_ID]);
      return terminer(etat, maintenantMs).etat;
    case "sonne":
      return aSonne(etat, maintenantMs) ? terminer(etat, maintenantMs).etat : etat;
    case "annuler":
      Notification.removePending([ALERTE_ID]);
      return annuler(etat);
    case "repos": {
      const e = commencerRepos(etat, maintenantMs);
      programmerAlerte("Pause terminée", "On reprend ? Touche pour lancer la séance suivante.", e.repos.finMs);
      return e;
    }
    case "finRepos":
      Notification.removePending([ALERTE_ID]);
      return { ...etat, repos: null, derniere: null };
    case "fermerBilan":
      return { ...etat, derniere: null };
    default:
      return etat;
  }
}

// ---------------------------------------------------------------------------------------------
// Interface plein écran (WebView). La page affiche l'état et renvoie chaque geste au script, qui
// enregistre, programme les alertes et lui renvoie le nouvel état.
// ---------------------------------------------------------------------------------------------

function page() {
  return `<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover,user-scalable=no">
<style>
:root{--fond:#0c0b0a;--carte:#171513;--ligne:#2a2622;--texte:#f5f2ee;--doux:#9c958d;--accent:#d4a373;--accent-doux:rgba(212,163,115,.16);--repos:#7fb59a;--alerte:#e07a6d;--sur-accent:#17120d}
@media (prefers-color-scheme:light){:root{--fond:#f7f5f2;--carte:#fff;--ligne:#e6e1da;--texte:#18181b;--doux:#6b6660;--accent:#8a5a32;--accent-doux:rgba(138,90,50,.12);--repos:#3d7d5e;--alerte:#b4483b;--sur-accent:#fff}}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent;margin:0}
html,body{height:100%;background:var(--fond);color:var(--texte);font:16px/1.35 -apple-system,system-ui,sans-serif;-webkit-user-select:none;user-select:none;overflow:hidden}
main{height:100%;display:flex;flex-direction:column;padding:calc(env(safe-area-inset-top) + 12px) 20px calc(env(safe-area-inset-bottom) + 16px)}
.haut{display:flex;align-items:center;justify-content:space-between;min-height:44px}
.statut{display:flex;align-items:center;gap:8px;font-size:13px;color:var(--doux)}
.point{width:8px;height:8px;border-radius:50%;background:var(--doux)}
.point.ok{background:var(--repos)}.point.ko{background:var(--alerte)}
.icone{width:44px;height:44px;border-radius:22px;border:1px solid var(--ligne);background:var(--carte);color:var(--texte);display:grid;place-items:center}
.icone svg{width:20px;height:20px}
.pastilles{display:flex;gap:8px;overflow-x:auto;padding:14px 0 4px;scrollbar-width:none;-webkit-mask-image:linear-gradient(90deg,#000 85%,transparent);mask-image:linear-gradient(90deg,#000 85%,transparent)}
.pastilles::-webkit-scrollbar{display:none}
.pastille{flex:none;min-height:40px;padding:0 16px;border-radius:20px;border:1px solid var(--ligne);background:var(--carte);color:var(--texte);font-size:15px}
.pastille.choisie{background:var(--accent);border-color:var(--accent);color:var(--sur-accent);font-weight:600}
.cadran{position:relative;flex:1;display:grid;place-items:center;min-height:120px;container-type:size;margin:8px 0}
.cadran svg{width:min(100cqw,100cqh,420px);height:min(100cqw,100cqh,420px);transform:rotate(-90deg)}
.piste{fill:none;stroke:var(--ligne);stroke-width:6}
.progres{fill:none;stroke:var(--accent);stroke-width:6;stroke-linecap:round;transition:stroke-dashoffset .4s linear,stroke .3s}
.repos .progres{stroke:var(--repos)}.en-pause .progres{opacity:.4}
.centre{position:absolute;text-align:center}
.temps{font-size:min(19vw,76px,22cqh);font-weight:200;letter-spacing:-1px;font-variant-numeric:tabular-nums}
.etiquette{margin-top:4px;font-size:15px;color:var(--doux);max-width:60cqw;margin-inline:auto;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.en-pause .temps{animation:clignote 1.6s ease-in-out infinite}
@keyframes clignote{50%{opacity:.35}}
.segments{display:flex;gap:6px;justify-content:center;margin:6px 0 14px}
.segment{min-height:40px;padding:0 14px;border-radius:12px;border:1px solid var(--ligne);background:transparent;color:var(--doux);font-size:15px}
.segment.choisi{background:var(--accent-doux);border-color:var(--accent);color:var(--texte);font-weight:600}
.sep{width:1px;background:var(--ligne);margin:6px 4px}
.actions{display:flex;flex-direction:column;gap:10px;align-items:stretch}
.ligne-boutons{display:flex;gap:10px}
.bouton{flex:1;min-height:56px;border-radius:28px;border:0;font-size:17px;font-weight:600;display:flex;align-items:center;justify-content:center;gap:10px}
.principal{background:var(--accent);color:var(--sur-accent)}
.secondaire{background:var(--carte);color:var(--texte);border:1px solid var(--ligne)}
.discret{background:transparent;color:var(--doux);min-height:44px;font-weight:500;font-size:15px}
.discret.confirmer{color:var(--alerte)}
.bilan{background:var(--carte);border:1px solid var(--ligne);border-radius:20px;padding:16px;text-align:center;margin-bottom:4px;color:var(--doux)}
.bilan b{display:block;font-size:22px;margin-bottom:2px;color:var(--texte)}
.bas{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:16px;padding-top:14px;border-top:1px solid var(--ligne)}
.stat b{display:block;font-size:20px;font-variant-numeric:tabular-nums}.stat span{font-size:12px;color:var(--doux)}
.bruit{min-height:44px;padding:0 14px;border-radius:22px;border:1px solid var(--ligne);background:var(--carte);color:var(--doux);font-size:14px}
.bruit.actif{color:var(--texte);border-color:var(--accent)}
.plein{position:fixed;inset:0;background:#000;color:#d8d4cf;display:flex;flex-direction:column;align-items:center;justify-content:space-between;padding:calc(env(safe-area-inset-top) + 16px) 24px calc(env(safe-area-inset-bottom) + 28px)}
.plein .fermer{align-self:flex-start;width:44px;height:44px;border-radius:22px;background:#fff;color:#000;border:0;font-size:20px}
.grands{display:flex;flex-direction:column;align-items:center;line-height:.86;font-weight:100;font-size:min(46vw,34vh);font-variant-numeric:tabular-nums;letter-spacing:-4px}
.grands .ss{color:#6f6a64}
.plein .rond{width:84px;height:84px;border-radius:42px;border:0;background:#1c1c1e;display:grid;place-items:center}
.plein .rond span{width:48px;height:48px;border-radius:24px;background:#fff;color:#000;display:grid;place-items:center;font-size:20px}
.plein .sous{color:#6f6a64;font-size:14px;margin-top:10px;text-align:center}
[hidden]{display:none!important}
</style></head><body>
<main id="app">
  <div class="haut">
    <div class="statut"><span id="point" class="point"></span><span id="statut">Connexion à Jarvis…</span></div>
    <button id="btnPlein" class="icone" aria-label="Plein écran"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg></button>
  </div>
  <div id="pastilles" class="pastilles"></div>
  <div id="cadran" class="cadran">
    <svg viewBox="0 0 220 220"><circle class="piste" cx="110" cy="110" r="100"/><circle id="progres" class="progres" cx="110" cy="110" r="100" stroke-dasharray="628.3" stroke-dashoffset="628.3"/></svg>
    <div class="centre"><div id="temps" class="temps">25:00</div><div id="etiquette" class="etiquette"></div></div>
  </div>
  <div id="reglages"><div class="segments" id="segments"></div></div>
  <div id="actions" class="actions"></div>
  <div class="bas">
    <div class="stat"><b id="total">—</b><span>aujourd'hui</span></div>
    <div class="stat" id="blocAttente" hidden><b id="attente">0</b><span>à envoyer</span></div>
    <button id="btnBruit" class="bruit">Bruit blanc</button>
  </div>
</main>
<div id="plein" class="plein" hidden>
  <button id="sortir" class="fermer" aria-label="Quitter le plein écran">✕</button>
  <div><div class="grands"><span id="mm">25</span><span id="ss" class="ss">00</span></div><div id="pleinSous" class="sous"></div></div>
  <button id="pleinAction" class="rond" aria-label="Lecture ou pause"><span id="pleinIcone">▶</span></button>
</div>
<script>
let V = null, attente = null, file = [], sonne = false, annulerArme = 0, audio = null, bruit = null;
const $ = (id) => document.getElementById(id);
function envoyer(a) { if (attente) { const f = attente; attente = null; f(a); } else file.push(a); }
function attendreAction(completion) { if (file.length) completion(file.shift()); else attente = completion; }
function afficher(vue) { V = vue; sonne = false; dessiner(true); }
const deux = (n) => String(n).padStart(2, "0");
function mmss(ms) { const s = Math.max(0, Math.round(ms / 1000)); return [deux(Math.floor(s / 60)), deux(s % 60)]; }
function duree(m) { m = Math.round(m); return m < 60 ? m + " min" : Math.floor(m / 60) + " h" + (m % 60 ? " " + deux(m % 60) : ""); }
function ecoule(a, t) { return Math.max(0, t - a.debutMs - (a.pauseCumulMs || 0) - (a.pauseDepuisMs ? t - a.pauseDepuisMs : 0)); }
function nom(c) { const d = V.domaines.find((x) => x[0] === c); return d ? d[1] : "Sans domaine"; }
function phase() { if (!V) return "pret"; if (V.active) return V.active.pauseDepuisMs ? "pause" : "travail"; if (V.repos) return "pauseCourte"; if (V.derniere) return "bilan"; return "pret"; }
function son() { try { audio = audio || new AudioContext(); audio.resume(); } catch (e) {} } // débloque le son au premier geste
function bip() { try { son(); [0, .25, .5].forEach((d) => { const o = audio.createOscillator(), g = audio.createGain(); o.frequency.value = 880; g.gain.setValueAtTime(.0001, audio.currentTime + d); g.gain.exponentialRampToValueAtTime(.3, audio.currentTime + d + .02); g.gain.exponentialRampToValueAtTime(.0001, audio.currentTime + d + .22); o.connect(g).connect(audio.destination); o.start(audio.currentTime + d); o.stop(audio.currentTime + d + .25); }); } catch (e) {} }
function basculerBruit() {
  son();
  if (bruit) { bruit.stop(); bruit = null; } else {
    const n = audio.sampleRate * 4, b = audio.createBuffer(1, n, audio.sampleRate), d = b.getChannelData(0); let dernier = 0;
    for (let i = 0; i < n; i++) { dernier = (dernier + .02 * (Math.random() * 2 - 1)) / 1.02; d[i] = dernier * 3.5; } // bruit brun, doux
    bruit = audio.createBufferSource(); bruit.buffer = b; bruit.loop = true; const g = audio.createGain(); g.gain.value = .35; bruit.connect(g).connect(audio.destination); bruit.start();
  }
  $("btnBruit").classList.toggle("actif", !!bruit); $("btnBruit").textContent = bruit ? "Bruit blanc ✓" : "Bruit blanc";
}
function bouton(txt, cls, action) { const b = document.createElement("button"); b.className = "bouton " + cls; b.innerHTML = txt; b.onclick = action; return b; }
function dessiner(complet) {
  if (!V) return;
  const t = Date.now(), p = phase(), a = V.active;
  let reste = 0, fraction = 0, etiquette = "";
  if (a) {
    const e = ecoule(a, t);
    if (a.mode === "pomodoro") { reste = Math.max(0, a.minutes * 60000 - e); fraction = e / (a.minutes * 60000); }
    else { reste = e; fraction = (e % 3600000) / 3600000; }
    etiquette = (p === "pause" ? "En pause · " : "") + nom(a.domaine) + (a.mode === "chrono" ? " · chrono" : "");
    if (a.mode === "pomodoro" && p === "travail" && reste === 0 && !sonne) { sonne = true; bip(); envoyer({ type: "sonne" }); }
  } else if (V.repos) {
    reste = Math.max(0, V.repos.finMs - t); fraction = 1 - reste / (5 * 60000); etiquette = "Pause · respire";
    if (reste === 0 && !sonne) { sonne = true; bip(); envoyer({ type: "finRepos" }); }
  } else { reste = V.mode === "pomodoro" ? V.duree * 60000 : 0; etiquette = V.mode === "pomodoro" ? "Pomodoro · " + nom(V.domaine) : "Chrono libre · " + nom(V.domaine); }
  const [m, s] = mmss(reste);
  $("temps").textContent = m + ":" + s; $("mm").textContent = m; $("ss").textContent = s;
  $("etiquette").textContent = etiquette; $("pleinSous").textContent = etiquette;
  $("progres").setAttribute("stroke-dashoffset", String(628.3 * (1 - Math.min(1, Math.max(0, fraction)))));
  $("cadran").className = "cadran" + (p === "pause" ? " en-pause" : "") + (p === "pauseCourte" ? " repos" : "");
  $("pleinIcone").textContent = p === "travail" ? "❚❚" : "▶";
  if (!complet) return;
  $("point").className = "point" + (V.enLigne === true ? " ok" : V.enLigne === false ? " ko" : "");
  $("statut").textContent = V.enLigne === true ? "Jarvis connecté" : V.enLigne === false ? "Hors ligne · envoi plus tard" : "Connexion à Jarvis…";
  $("total").textContent = V.total === null ? "—" : duree(V.total);
  $("attente").textContent = V.attente; $("blocAttente").hidden = !V.attente;
  const pret = p === "pret" || p === "bilan";
  const pas = $("pastilles"); pas.innerHTML = "";
  const choisi = a ? a.domaine : V.domaine;
  V.domaines.forEach(([c, n]) => { const b = document.createElement("button"); b.className = "pastille" + (c === choisi ? " choisie" : ""); b.textContent = n; b.style.opacity = pret || c === choisi ? 1 : .35; b.onclick = () => pret && envoyer({ type: "reglages", domaine: c }); pas.appendChild(b); });
  const seg = $("segments"); seg.innerHTML = ""; $("reglages").hidden = !pret;
  const ajouterSeg = (txt, choisi_, action) => { const b = document.createElement("button"); b.className = "segment" + (choisi_ ? " choisi" : ""); b.textContent = txt; b.onclick = action; seg.appendChild(b); };
  V.durees.forEach((d) => ajouterSeg(d + " min", V.mode === "pomodoro" && V.duree === d, () => envoyer({ type: "reglages", mode: "pomodoro", duree: d })));
  const sep = document.createElement("span"); sep.className = "sep"; seg.appendChild(sep);
  ajouterSeg("Chrono", V.mode === "chrono", () => envoyer({ type: "reglages", mode: "chrono" }));
  const act = $("actions"); act.innerHTML = "";
  const arme = Date.now() < annulerArme;
  const annulerBtn = () => bouton(arme ? "Toucher encore pour annuler" : "Annuler la séance", "discret" + (arme ? " confirmer" : ""), () => { if (Date.now() < annulerArme) { annulerArme = 0; envoyer({ type: "annuler" }); } else { annulerArme = Date.now() + 3000; dessiner(true); setTimeout(() => dessiner(true), 3100); } });
  if (p === "pret") act.appendChild(bouton("▶&nbsp; Commencer", "principal", () => { son(); envoyer({ type: "demarrer" }); }));
  if (p === "travail" || p === "pause") {
    const l = document.createElement("div"); l.className = "ligne-boutons";
    l.appendChild(p === "travail" ? bouton("❚❚&nbsp; Pause", "principal", () => envoyer({ type: "pause" })) : bouton("▶&nbsp; Reprendre", "principal", () => envoyer({ type: "reprendre" })));
    l.appendChild(bouton("■&nbsp; Terminer", "secondaire", () => envoyer({ type: "terminer" })));
    act.appendChild(l); act.appendChild(annulerBtn());
  }
  if (p === "pauseCourte") act.appendChild(bouton("Passer la pause", "secondaire", () => envoyer({ type: "finRepos" })));
  if (p === "bilan") {
    const d = V.derniere, b = document.createElement("div"); b.className = "bilan";
    b.innerHTML = d.minutes >= 1 ? "<b>" + duree(d.minutes) + " enregistrées</b>" + nom(d.domaine) + (V.attente ? " · envoi dès que Jarvis répond" : " · envoyé à Jarvis") : "<b>Moins d'une minute</b>rien d'enregistré";
    act.appendChild(b);
    const l = document.createElement("div"); l.className = "ligne-boutons";
    l.appendChild(bouton("Pause 5 min", "secondaire", () => envoyer({ type: "repos" })));
    l.appendChild(bouton("▶&nbsp; Suivante", "principal", () => { son(); envoyer({ type: "demarrer" }); }));
    act.appendChild(l);
  }
}
$("btnBruit").onclick = basculerBruit;
$("btnPlein").onclick = () => { $("plein").hidden = false; };
$("sortir").onclick = () => { $("plein").hidden = true; };
$("pleinAction").onclick = () => { const p = phase(); if (p === "travail") envoyer({ type: "pause" }); else if (p === "pause") envoyer({ type: "reprendre" }); else if (p === "pret" || p === "bilan") { son(); envoyer({ type: "demarrer" }); } };
setInterval(() => dessiner(false), 250);
</script></body></html>`;
}

function vue(etat, reseau) {
  const local = minutesDuJour(etat, Date.now());
  return {
    active: etat.active,
    repos: etat.repos,
    derniere: etat.derniere,
    domaine: etat.domaine,
    duree: etat.duree,
    mode: etat.mode,
    domaines: DOMAINES,
    durees: DUREES,
    total: reseau.total !== null ? reseau.total + local : local || null,
    attente: etat.attente.length,
    enLigne: reseau.enLigne,
  };
}

async function interface_(etat) {
  const wv = new WebView();
  await wv.loadHTML(page());
  let fermee = false;
  const fermeture = wv.present(true).then(() => {
    fermee = true;
  });
  let reseau = { total: null, enLigne: null };
  const montrer = () => wv.evaluateJavaScript(`afficher(${JSON.stringify(vue(etat, reseau))})`, false);
  const synchro = async () => {
    const r = await synchroniser(etat);
    etat = sansEnvoyees(etat, r.envoyees);
    sauver(etat);
    reseau = { total: r.total, enLigne: r.enLigne };
    if (!fermee) await montrer();
  };

  await montrer(); // tout de suite, sans attendre le réseau
  await synchro(); // les gestes faits pendant ce temps attendent dans la page

  while (!fermee) {
    const action = await Promise.race([wv.evaluateJavaScript("attendreAction(completion)", true), fermeture]);
    if (fermee || !action) break;
    etat = agir(etat, action, Date.now());
    sauver(etat);
    await montrer();
    if (action.type === "terminer" || action.type === "sonne") await synchro(); // envoi immédiat
  }
  return etat;
}

// ---------------------------------------------------------------------------------------------
// Widget : sombre, compte à rebours, heure de fin et barre de progression.
// ---------------------------------------------------------------------------------------------

function barre(fraction, couleur) {
  const dc = new DrawContext();
  dc.size = new Size(300, 10);
  dc.opaque = false;
  dc.respectScreenScale = true;
  const fond = new Path();
  fond.addRoundedRect(new Rect(0, 0, 300, 10), 5, 5);
  dc.addPath(fond);
  dc.setFillColor(new Color("#ffffff", 0.14));
  dc.fillPath();
  const f = Math.min(1, Math.max(0, fraction));
  if (f > 0) {
    const p = new Path();
    p.addRoundedRect(new Rect(0, 0, Math.max(10, 300 * f), 10), 5, 5);
    dc.addPath(p);
    dc.setFillColor(couleur);
    dc.fillPath();
  }
  return dc.getImage();
}

function creerWidget(etat, total) {
  const famille = config.widgetFamily || "small";
  const accessoire = famille.startsWith("accessory");
  const maintenant = Date.now();
  const a = etat.active;
  const fin = finPrevue(a);
  const enRepos = !a && etat.repos && etat.repos.finMs > maintenant;
  const w = new ListWidget();
  w.url = lienScript();
  const prochain = fin !== null ? fin : enRepos ? etat.repos.finMs : maintenant + 15 * 60000;
  w.refreshAfterDate = new Date(prochain + 1000); // à la fin du Pomodoro, le widget l'enregistre

  const ACCENT = new Color("#d4a373");
  const REPOS = new Color("#7fb59a");
  const BLANC = new Color("#f5f2ee");
  const DOUX = new Color("#9c958d");
  const texte = (t, police, couleur) => {
    const l = w.addText(t);
    l.font = police;
    if (!accessoire) l.textColor = couleur;
    l.lineLimit = 1;
    l.minimumScaleFactor = 0.7;
    return l;
  };
  const compteur = (ms, taille) => {
    const d = w.addDate(new Date(ms));
    d.applyTimerStyle();
    d.font = accessoire ? Font.semiboldMonospacedSystemFont(taille) : Font.lightMonospacedSystemFont(taille);
    if (!accessoire) d.textColor = BLANC;
    d.lineLimit = 1;
    d.minimumScaleFactor = 0.6;
    return d;
  };
  const progression = (fraction, couleur) => {
    if (!accessoire) w.addImage(barre(fraction, couleur)).imageSize = new Size(300, 6);
  };
  const resteTxt = (ms) => {
    const s = Math.round(ms / 1000);
    return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
  };

  if (famille === "accessoryInline") {
    if (a && fin !== null) texte(`${nomDomaine(a.domaine)} · fin ${heureCourte(fin)}`, Font.systemFont(12), BLANC);
    else if (a) texte(`${nomDomaine(a.domaine)} · ${a.pauseDepuisMs ? "en pause" : "chrono"}`, Font.systemFont(12), BLANC);
    else texte(`Focus ${duree(total || 0)}`, Font.systemFont(12), BLANC);
    return w;
  }

  if (!accessoire) {
    const g = new LinearGradient();
    g.colors = [new Color("#1d1915"), new Color("#0c0b0a")];
    g.locations = [0, 1];
    w.backgroundGradient = g;
    w.setPadding(14, 16, 14, 16);
  }
  const titre = (t, couleur) => texte(t.toUpperCase(), Font.semiboldSystemFont(11), couleur);
  const espace = () => {
    if (!accessoire) w.addSpacer();
  };
  const grand = accessoire ? 22 : famille === "small" ? 38 : 46;

  if (a && a.pauseDepuisMs) {
    titre(`${nomDomaine(a.domaine)} · en pause`, DOUX);
    espace();
    const reste = resteMs(a, maintenant);
    texte(reste !== null ? resteTxt(reste) : duree(ecouleMs(a, maintenant) / 60000), Font.lightMonospacedSystemFont(grand), DOUX);
    if (!accessoire) {
      texte("Touche pour reprendre", Font.systemFont(12), DOUX);
      w.addSpacer(8);
      if (reste !== null) progression(1 - reste / (a.minutes * 60000), DOUX);
    }
  } else if (a) {
    titre(`${nomDomaine(a.domaine)} · ${a.mode === "pomodoro" ? "focus" : "chrono"}`, ACCENT);
    espace();
    compteur(fin !== null ? fin : a.debutMs + (a.pauseCumulMs || 0), grand);
    if (!accessoire) {
      texte(fin !== null ? `fin à ${heureCourte(fin)}` : `depuis ${heureCourte(a.debutMs)}`, Font.systemFont(12), DOUX);
      w.addSpacer(8);
      if (fin !== null) progression(ecouleMs(a, maintenant) / (a.minutes * 60000), ACCENT);
    }
  } else if (enRepos) {
    titre("Pause", REPOS);
    espace();
    compteur(etat.repos.finMs, grand);
    if (!accessoire) {
      texte(`reprise à ${heureCourte(etat.repos.finMs)}`, Font.systemFont(12), DOUX);
      w.addSpacer(8);
      progression(1 - (etat.repos.finMs - maintenant) / (REPOS_MIN * 60000), REPOS);
    }
  } else {
    titre("Concentration", ACCENT);
    espace();
    const fait = (total || 0) + minutesDuJour(etat, maintenant);
    texte(duree(fait), Font.boldRoundedSystemFont(accessoire ? 22 : famille === "small" ? 34 : 40), BLANC);
    if (!accessoire) {
      texte("aujourd'hui", Font.systemFont(12), DOUX);
      w.addSpacer(8);
      texte(`▶ ${etat.mode === "pomodoro" ? `${etat.duree} min` : "Chrono"} · ${nomDomaine(etat.domaine)}`, Font.mediumSystemFont(12), ACCENT);
    }
  }
  if (!accessoire && etat.attente.length) {
    w.addSpacer(4);
    texte(`${etat.attente.length} à envoyer`, Font.systemFont(11), DOUX);
  }
  return w;
}

async function principal() {
  let etat = charger();
  // Pomodoro sonné, pause finie : l'état se met à jour même sans interface (widget, alerte).
  if (aSonne(etat, Date.now())) etat = terminer(etat, Date.now()).etat;
  if (etat.repos && etat.repos.finMs <= Date.now()) etat = { ...etat, repos: null };
  sauver(etat);

  if (config.runsInWidget) {
    const r = await synchroniser(etat);
    etat = sansEnvoyees(etat, r.envoyees);
    sauver(etat);
    Script.setWidget(creerWidget(etat, r.total));
  } else if (config.runsWithSiri) {
    // « Dis Siri, Jarvis Minuteur » : lance un Pomodoro, ou arrête celui en cours.
    let dit;
    if (etat.active) {
      etat = agir(etat, { type: "terminer" }, Date.now());
      const fait = etat.derniere.minutes;
      dit = fait >= 1 ? `Séance arrêtée : ${duree(fait)} enregistrées.` : "Séance annulée.";
      if (fait < 1) etat = { ...etat, derniere: null };
    } else {
      etat = agir({ ...etat, mode: "pomodoro" }, { type: "demarrer" }, Date.now());
      dit = `Pomodoro de ${etat.duree} minutes lancé, ${nomDomaine(etat.domaine)}.`;
    }
    sauver(etat);
    const r = await synchroniser(etat);
    sauver(sansEnvoyees(etat, r.envoyees));
    Script.setShortcutOutput(dit);
  } else {
    etat = await interface_(etat);
    sauver(etat);
  }
  Script.complete();
}

if (typeof Script !== "undefined") {
  await principal();
} else if (typeof module !== "undefined") {
  module.exports = {
    etatVide,
    lireEtat,
    demarrer,
    ecouleMs,
    finPrevue,
    resteMs,
    aSonne,
    mettreEnPause,
    reprendre,
    terminer,
    annuler,
    commencerRepos,
    heureLocale,
    corpsSeance,
    apresEnvoi,
    sansEnvoyees,
    minutesDuJour,
    duree,
    page,
    agir,
    vue,
  };
}

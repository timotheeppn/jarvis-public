"use client";

import { Maximize2, Pause, Play, SkipForward, Square, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import { LienAnime } from "@/components/Liens";
import Reacteur from "@/components/Reacteur";
import { appel, envoyer, ErreurApi } from "@/lib/client";
import type { EtatConcentration, EtatMinuteur, Objectif, ReponseMinuteur } from "@/lib/types";

type Mode = "chrono" | "minuteur";
type Prereglage = "25/5" | "50/10" | "90/20" | "perso";

const PREREGLAGES: Record<Exclude<Prereglage, "perso">, [number, number]> = {
  "25/5": [25, 5],
  "50/10": [50, 10],
  "90/20": [90, 20],
};
const SEANCES_SERIE = 4;
// Relecture du serveur, pour suivre les autres appareils : vite quand une séance est ouverte.
const SUIVI_ACTIF_MS = 5_000;
const SUIVI_REPOS_MS = 15_000;

const deux = (n: number) => String(n).padStart(2, "0");
// MM:SS, ou H:MM:SS au-delà d'une heure
const temps = (s: number) => {
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  return h > 0 ? `${h}:${deux(m)}:${deux(s % 60)}` : `${deux(m)}:${deux(s % 60)}`;
};

const LIBELLE_PHASE: Record<string, string> = {
  travail: "Travail",
  pause: "Pause",
  pret: "Pause terminée",
  suspendu: "En pause",
  inactif: "Prêt",
};

// Son doux et court (deux notes), sans fichier. Créé au premier clic : les navigateurs l'exigent.
// Le contexte audio n'est créé qu'au premier clic (Démarrer) : les navigateurs bloquent le son
// tant que l'utilisateur n'a pas interagi avec la page (politique d'autoplay).
function useCarillon() {
  const ctx = useRef<AudioContext | null>(null);
  const preparer = () => {
    try {
      ctx.current ??= new AudioContext();
      void ctx.current.resume();
    } catch {
      /* pas de son disponible */
    }
  };
  const jouer = () => {
    const c = ctx.current;
    if (!c) return;
    [659.25, 880].forEach((f, i) => {
      const o = c.createOscillator();
      const g = c.createGain();
      const t = c.currentTime + i * 0.22;
      o.type = "sine";
      o.frequency.value = f;
      g.gain.setValueAtTime(0, t);
      g.gain.linearRampToValueAtTime(0.12, t + 0.03);
      g.gain.exponentialRampToValueAtTime(0.0001, t + 0.5);
      o.connect(g).connect(c.destination);
      o.start(t);
      o.stop(t + 0.55);
    });
  };
  return { preparer, jouer };
}

// Bruit brun (bruit blanc filtré, plus doux sur la durée), généré sans fichier. Coupé en quittant la page.
function useBruitBlanc() {
  const ctx = useRef<AudioContext | null>(null);
  const source = useRef<AudioBufferSourceNode | null>(null);
  const [actif, setActif] = useState(false);
  const couper = () => {
    try {
      source.current?.stop();
    } catch {
      /* déjà arrêté */
    }
    source.current = null;
    setActif(false);
  };
  const basculer = () => {
    if (source.current) return couper();
    try {
      const c = (ctx.current ??= new AudioContext());
      void c.resume();
      const n = c.sampleRate * 4;
      const tampon = c.createBuffer(1, n, c.sampleRate);
      const d = tampon.getChannelData(0);
      let dernier = 0;
      for (let i = 0; i < n; i++) {
        dernier = (dernier + 0.02 * (Math.random() * 2 - 1)) / 1.02;
        d[i] = dernier * 3.5;
      }
      const src = c.createBufferSource();
      src.buffer = tampon;
      src.loop = true;
      const g = c.createGain();
      g.gain.value = 0.35;
      src.connect(g).connect(c.destination);
      src.start();
      source.current = src;
      setActif(true);
    } catch {
      /* pas de son disponible */
    }
  };
  useEffect(() => couper, []);
  return { actif, basculer };
}

const lireLocal = (cle: string) => {
  try {
    return localStorage.getItem(cle);
  } catch {
    return null;
  }
};
const ecrireLocal = (cle: string, valeur: string) => {
  try {
    localStorage.setItem(cle, valeur);
  } catch {
    /* préférence non gardée, sans gravité */
  }
};

// Chrono et minuteur Pomodoro. Les heures de début et de fin viennent du serveur :
// rien ne dérive, et tout survit à un rechargement ou à un onglet en arrière-plan.
/**
 * Chrono et minuteur Pomodoro.
 * Source de vérité : le serveur (heure de début, heure de fin de phase). Le navigateur ne fait
 * que décompter entre deux réponses, recalé à chaque réponse (`repere`) : rien ne dérive, et un
 * onglet en arrière-plan (minuteries ralenties par le navigateur) retrouve l'heure juste en
 * revenant au premier plan (`visibilitychange` → `verifier`).
 * Une fin de phase détectée localement déclenche une lecture du serveur, qui fait réellement
 * avancer la phase et renvoie les `evenements` à annoncer (son, notification, aria-live).
 * `disposition` : « bande », la même chose couchée, cadran à gauche et réglages à droite, pour le
 * ScreenPad (EcranVue.tsx) ; « carte », le cadran, le domaine et les boutons seulement, pour la carte
 * Concentration du tableau de bord (la durée et le reste se règlent sur la page).
 * Plusieurs appareils : tant que la page est visible, elle relit le serveur (`SUIVI_*_MS`) ; une
 * pause ou un arrêt fait sur l'iPhone se voit sur le PC, et inversement.
 * `raccourcis` : touches Espace et F, coupées sur l'accueil (Espace y fait défiler la page).
 */
export default function ChronoVue({ initial, domaines, objectifs, disposition = "page", raccourcis = true }: { initial: ReponseMinuteur; domaines: Record<string, string>; objectifs: Objectif[]; disposition?: "page" | "bande" | "carte"; raccourcis?: boolean }) {
  const carte = disposition === "carte";
  const bande = disposition !== "page"; // hors de sa page : orbe au creux du cadran, titre de l'onglet laissé
  const [etat, setEtat] = useState<EtatConcentration>(initial.concentration);
  const [minuteur, setMinuteur] = useState<EtatMinuteur>(initial.minuteur);
  const [mode, setMode] = useState<Mode>(initial.minuteur.phase !== "inactif" ? "minuteur" : "chrono");
  const [domaine, setDomaine] = useState(initial.minuteur.domaine ?? (initial.concentration.active ?? initial.concentration.en_pause)?.domaine ?? "projet-perso");
  const [objectifId, setObjectifId] = useState<string>(String(initial.minuteur.objectif_id ?? initial.concentration.active?.objectif_id ?? ""));
  const [prereglage, setPrereglage] = useState<Prereglage>("25/5");
  const [perso, setPerso] = useState({ travail: "25", pause: "5" });
  const [pauseLongue, setPauseLongue] = useState(initial.minuteur.pause_longue);
  const [erreur, setErreur] = useState<string | null>(null);
  const [annonce, setAnnonce] = useState("");
  const [envoi, setEnvoi] = useState(false);
  // Repères locaux recalés à chaque réponse du serveur (Date.now() au moment de la réponse).
  const [repere, setRepere] = useState(() => ({
    chrono: initial.concentration.active ? Date.now() - (initial.concentration.active.ecoule_s ?? 0) * 1000 : null,
    fin: initial.minuteur.reste_s != null && ["travail", "pause"].includes(initial.minuteur.phase) ? Date.now() + initial.minuteur.reste_s * 1000 : null,
  }));
  const [maintenant, setMaintenant] = useState(() => Date.now());
  const carillon = useCarillon();
  const bruit = useBruitBlanc();
  const [plein, setPlein] = useState(false);
  const verifEnCours = useRef(false);
  const actions = useRef(0); // compte les actions : une lecture partie avant l'une d'elles est périmée
  const dernier = useRef(initial); // dernière réponse appliquée, pour voir ce qui a changé
  const router = useRouter();

  // Préférences d'affichage (mode, préréglage) : simple confort, gardé dans ce navigateur.
  useEffect(() => {
    const m = lireLocal("jarvis:chrono-mode");
    if (initial.minuteur.phase === "inactif" && !initial.concentration.active && !initial.concentration.en_pause && (m === "chrono" || m === "minuteur" || carte)) setMode(m === "chrono" ? "chrono" : "minuteur");
    const p = lireLocal("jarvis:prereglage");
    if (p && (p in PREREGLAGES || p === "perso")) setPrereglage(p as Prereglage);
    const t = lireLocal("jarvis:perso");
    if (t) {
      try {
        setPerso(JSON.parse(t));
      } catch {
        /* ignoré */
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const appliquer = useCallback((r: ReponseMinuteur) => {
    const t = Date.now();
    const avant = dernier.current;
    dernier.current = r;
    // Une séance s'est ouverte ou close (ici ou ailleurs) : sessions et courbe de la page à relire.
    if (r.concentration.active?.id !== avant.concentration.active?.id) router.refresh();
    setEtat(r.concentration);
    setMinuteur(r.minuteur);
    setRepere({
      chrono: r.concentration.active ? t - (r.concentration.active.ecoule_s ?? 0) * 1000 : null,
      fin: r.minuteur.reste_s != null && ["travail", "pause"].includes(r.minuteur.phase) ? t + r.minuteur.reste_s * 1000 : null,
    });
    setMaintenant(t);
    // Le serveur n'annonce une fin de phase qu'au premier appareil qui la lit ; les autres la
    // reconnaissent au changement de phase (ces passages n'ont pas d'autre cause).
    const passage = `${avant.minuteur.phase}>${r.minuteur.phase}`;
    const fin = r.minuteur.evenements.at(-1) ?? (passage === "travail>pause" ? "fin-travail" : passage === "pause>pret" ? "fin-pause" : null);
    if (fin) {
      const message =
        fin === "fin-travail"
          ? `Séance terminée. Pause de ${Math.round((r.minuteur.duree_phase_s ?? 0) / 60)} minutes.`
          : "Pause terminée. Prêt pour la séance suivante ?";
      setAnnonce(message);
      carillon.jouer();
      try {
        if (document.hidden && "Notification" in window && Notification.permission === "granted") {
          new Notification("Jarvis", { body: message, tag: "jarvis-minuteur" });
        }
      } catch {
        /* notifications indisponibles */
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Horloge locale : seulement pour l'affichage. Les fins de phase sont confirmées par le serveur.
  const tourne = repere.chrono !== null || repere.fin !== null;
  useEffect(() => {
    if (!tourne) return;
    const id = setInterval(() => setMaintenant(Date.now()), 250);
    return () => clearInterval(id);
  }, [tourne]);

  // Écran allumé tant que ça tourne (iPad posé sur le bureau). Le navigateur relâche le verrou
  // quand la page passe en arrière-plan : on le redemande au retour. Sans support : rien.
  useEffect(() => {
    if (!tourne || !("wakeLock" in navigator)) return;
    let verrou: WakeLockSentinel | null = null;
    let fini = false;
    const demander = async () => {
      if (document.visibilityState !== "visible") return;
      try {
        verrou = await navigator.wakeLock.request("screen");
        if (fini) void verrou.release();
      } catch {
        /* refusé (batterie faible, etc.) : l'écran s'éteindra normalement */
      }
    };
    void demander();
    document.addEventListener("visibilitychange", demander);
    return () => {
      fini = true;
      document.removeEventListener("visibilitychange", demander);
      void verrou?.release();
    };
  }, [tourne]);

  // Garde contre les appels concurrents : la minuterie peut redemander pendant une réponse lente.
  const verifier = useCallback(async () => {
    if (verifEnCours.current) return;
    verifEnCours.current = true;
    const partieA = actions.current;
    try {
      const r = await appel<ReponseMinuteur>("minuteur");
      if (partieA === actions.current) appliquer(r);
    } catch {
      /* on réessaiera au prochain passage */
    } finally {
      verifEnCours.current = false;
    }
  }, [appliquer]);

  // Phase échue côté affichage → on demande au serveur de faire avancer le minuteur.
  useEffect(() => {
    if (repere.fin !== null && maintenant >= repere.fin) void verifier();
  }, [maintenant, repere.fin, verifier]);

  // Retour sur l'onglet : on se recale tout de suite.
  useEffect(() => {
    const visible = () => document.visibilityState === "visible" && void verifier();
    document.addEventListener("visibilitychange", visible);
    return () => document.removeEventListener("visibilitychange", visible);
  }, [verifier]);

  // Séance ouverte, ici ou sur un autre appareil : l'affichage passe au mode qui tourne.
  const modeOuvert: Mode | null = minuteur.phase !== "inactif" ? "minuteur" : etat.active || etat.en_pause ? "chrono" : null;
  useEffect(() => {
    if (modeOuvert) setMode(modeOuvert);
  }, [modeOuvert]);

  const suivi = modeOuvert ? SUIVI_ACTIF_MS : SUIVI_REPOS_MS;
  useEffect(() => {
    const id = setInterval(() => document.visibilityState === "visible" && void verifier(), suivi);
    return () => clearInterval(id);
  }, [suivi, verifier]);

  async function agir(chemin: string, corps?: unknown) {
    setEnvoi(true);
    setErreur(null);
    actions.current++;
    try {
      const r = await envoyer<ReponseMinuteur | EtatConcentration>(chemin, "POST", corps);
      actions.current++;
      if ("minuteur" in r) appliquer(r);
      else appliquer({ minuteur: { ...minuteur, evenements: [] }, concentration: r });
      return true;
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : "Erreur inattendue.");
      void verifier(); // souvent un autre appareil a agi entre-temps : on se recale
      return false;
    } finally {
      setEnvoi(false);
    }
  }

  // ─── Valeurs affichées ───
  const enChrono = mode === "chrono";
  const chronoActif = etat.active !== null;
  const chronoEnPause = etat.en_pause !== null;
  const ecoule = repere.chrono === null ? (etat.en_pause?.ecoule_s ?? 0) : Math.max(0, Math.floor((maintenant - repere.chrono) / 1000));
  const phase = minuteur.phase;
  const phaseVisible = phase === "suspendu" ? minuteur.phase_suspendue : phase;
  const enPausePomodoro = phaseVisible === "pause" || phase === "pret";
  const reste =
    repere.fin !== null ? Math.max(0, Math.ceil((repere.fin - maintenant) / 1000)) : phase === "suspendu" ? (minuteur.reste_s ?? 0) : null;
  const [travailChoisi, pauseChoisie] = prereglage === "perso" ? [Number(perso.travail), Number(perso.pause)] : PREREGLAGES[prereglage];
  const persoInvalide =
    prereglage === "perso" &&
    [travailChoisi, pauseChoisie].some((v) => !Number.isInteger(v) || v < 1 || v > 180) &&
    "Durées entre 1 et 180 minutes (nombres entiers).";
  const dureePhase = minuteur.duree_phase_s ?? travailChoisi * 60;
  const afficheMinuteur = reste ?? (phase === "pret" ? 0 : travailChoisi * 60);
  const secondes = enChrono ? ecoule : afficheMinuteur;
  const texte = temps(secondes);
  const part = enChrono ? (ecoule % 3600) / 3600 : reste === null ? 0 : 1 - reste / Math.max(dureePhase, 1);
  const couleur = !enChrono && enPausePomodoro ? "var(--ok)" : "var(--accent)";
  const minuteurActif = phase !== "inactif";
  const reglagesBloques = minuteurActif || chronoActif || chronoEnPause;

  // Titre de l'onglet : temps restant (minuteur) ou écoulé (chrono).
  const titrePage = useRef("Concentration — Jarvis");
  useEffect(() => {
    const titre = document.title;
    if (bande) titrePage.current = titre; // au repos, la bande et l'accueil gardent leur titre
    return () => {
      document.title = titre;
    };
  }, [bande]);
  useEffect(() => {
    if (!enChrono && (phase === "travail" || phase === "pause")) document.title = `${texte} · ${LIBELLE_PHASE[phase]} — Jarvis`;
    else if (enChrono && chronoActif) document.title = `${texte} · Chrono — Jarvis`;
    else document.title = titrePage.current;
  }, [texte, phase, enChrono, chronoActif]);

  // ─── Actions ───
  async function demarrerMinuteur() {
    if (persoInvalide) {
      setErreur(persoInvalide);
      return;
    }
    carillon.preparer();
    try {
      if ("Notification" in window && Notification.permission === "default") void Notification.requestPermission();
    } catch {
      /* notifications indisponibles */
    }
    const ok = await agir("minuteur/demarrer", {
      travail_min: travailChoisi,
      pause_min: pauseChoisie,
      pause_longue: pauseLongue,
      domaine,
      objectif_id: objectifId ? Number(objectifId) : null,
    });
    if (ok) setAnnonce(`Séance de travail lancée : ${travailChoisi} minutes.`);
  }

  const actionPrincipale = enChrono
    ? chronoActif
      ? { libelle: "Pause", icone: Pause, faire: () => agir("concentration/pause") }
      : {
          libelle: chronoEnPause ? "Reprendre" : "Commencer",
          icone: Play,
          faire: () => {
            carillon.preparer();
            return chronoEnPause
              ? agir("concentration/reprendre")
              : agir("concentration/demarrer", { domaine, objectif_id: objectifId ? Number(objectifId) : null });
          },
        }
    : phase === "travail" || phase === "pause"
      ? { libelle: "Pause", icone: Pause, faire: () => agir("minuteur/pause") }
      : phase === "suspendu"
        ? { libelle: "Reprendre", icone: Play, faire: () => agir("minuteur/reprendre") }
        : { libelle: phase === "pret" ? "Séance suivante" : "Commencer", icone: Play, faire: demarrerMinuteur };

  // Espace : action principale, sauf si le focus est dans un champ ou sur un bouton.
  const principale = useRef(actionPrincipale);
  principale.current = actionPrincipale;
  useEffect(() => {
    if (!raccourcis) return;
    const clavier = (e: KeyboardEvent) => {
      if (e.code !== "Space" || e.repeat || e.ctrlKey || e.metaKey || e.altKey) return;
      if ((e.target as HTMLElement | null)?.closest("input, textarea, select, button, a, [role='radio'], dialog")) return;
      e.preventDefault();
      void principale.current.faire();
    };
    window.addEventListener("keydown", clavier);
    return () => window.removeEventListener("keydown", clavier);
  }, [raccourcis]);

  function ouvrirPlein() {
    setPlein(true);
    try {
      // Vrai plein écran quand le navigateur le permet (PC, iPad) ; sinon le calque noir suffit.
      if (!document.fullscreenElement) void document.documentElement.requestFullscreen?.().catch(() => {});
    } catch {
      /* non pris en charge (iPhone) */
    }
  }
  function fermerPlein() {
    setPlein(false);
    try {
      if (document.fullscreenElement) void document.exitFullscreen();
    } catch {
      /* rien à quitter */
    }
  }
  // Sortie du plein écran natif (Échap du navigateur) : on ferme aussi le calque.
  useEffect(() => {
    const sortie = () => !document.fullscreenElement && setPlein(false);
    document.addEventListener("fullscreenchange", sortie);
    return () => document.removeEventListener("fullscreenchange", sortie);
  }, []);
  const pleinRef = useRef(plein);
  pleinRef.current = plein;
  useEffect(() => {
    const clavier = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement | null)?.closest("input, textarea, select")) return;
      if (e.key === "Escape" && pleinRef.current) fermerPlein();
      else if (raccourcis && (e.key === "f" || e.key === "F") && !e.ctrlKey && !e.metaKey && !e.altKey && !pleinRef.current) ouvrirPlein();
    };
    window.addEventListener("keydown", clavier);
    return () => window.removeEventListener("keydown", clavier);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function changerMode(m: Mode) {
    setMode(m);
    ecrireLocal("jarvis:chrono-mode", m);
  }

  function touchesSegment(e: React.KeyboardEvent) {
    if (!["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(e.key)) return;
    e.preventDefault();
    const m: Mode = mode === "chrono" ? "minuteur" : "chrono";
    changerMode(m);
    (e.currentTarget.querySelector(`[data-mode="${m}"]`) as HTMLElement | null)?.focus();
  }

  const titreObjectif = (id: number | null) => objectifs.find((o) => o.id === id)?.titre;
  const Icone = actionPrincipale.icone;
  const pleines = minuteur.cycles === 0 ? 0 : minuteur.cycles % SEANCES_SERIE || (enPausePomodoro ? SEANCES_SERIE : 0);
  const domaineAffiche = enChrono ? ((etat.active ?? etat.en_pause)?.domaine ?? domaine) : minuteurActif ? (minuteur.domaine ?? domaine) : domaine;
  const nomDomaine = domaines[domaineAffiche ?? ""] ?? "Sans domaine";
  const statut = enChrono
    ? chronoActif
      ? `Chrono en cours${titreObjectif(etat.active?.objectif_id ?? null) ? ` · ${titreObjectif(etat.active?.objectif_id ?? null)}` : ""}`
      : chronoEnPause
        ? "En pause, sur tous tes appareils. Le temps déjà fait est enregistré."
        : "Choisis un domaine et lance le chrono."
    : phase === "inactif"
      ? `${travailChoisi} min de travail, ${pauseChoisie} min de pause.`
      : phase === "pret"
        ? "Pause terminée. Lance la séance suivante quand tu veux."
        : phase === "suspendu"
          ? `${LIBELLE_PHASE[minuteur.phase_suspendue ?? "travail"]} en pause · ${temps(minuteur.reste_s ?? 0)} restantes`
          : phase === "pause"
            ? (minuteur.duree_phase_s ?? 0) >= 15 * 60 && minuteur.pause_longue && minuteur.cycles % SEANCES_SERIE === 0
              ? "Pause longue : lève-toi, bois de l'eau."
              : "Pause : décroche un peu de l'écran."
            : titreObjectif(minuteur.objectif_id)
              ? `Objectif : ${titreObjectif(minuteur.objectif_id)}`
              : "Au travail.";
  const suspendu = enChrono ? chronoEnPause : phase === "suspendu";
  const CIRCONFERENCE = 2 * Math.PI * 54;
  // Plein écran : minutes en haut, secondes en bas (au-delà d'une heure : « 1:05 » puis les secondes).
  const [hautPlein, basPlein] = (() => {
    const morceaux = texte.split(":");
    return [morceaux.slice(0, -1).join(":"), morceaux.at(-1) ?? "00"];
  })();

  // ─── Morceaux communs aux deux dispositions ───
  const entete = (
  <div className="flex w-full items-center justify-between gap-3">
    <div role="radiogroup" aria-label="Mode" className="segment" onKeyDown={touchesSegment}>
      {(["minuteur", "chrono"] as const).map((m) => (
        <button
          key={m}
          type="button"
          role="radio"
          data-mode={m}
          aria-checked={mode === m}
          tabIndex={mode === m ? 0 : -1}
          disabled={reglagesBloques && mode !== m}
          onClick={() => changerMode(m)}
        >
          {m === "chrono" ? "Chrono" : "Minuteur"}
        </button>
      ))}
    </div>
    <button type="button" className="bouton flex h-11 w-11 shrink-0 items-center justify-center !p-0" aria-label="Plein écran" title="Plein écran" onClick={ouvrirPlein}>
      <Maximize2 aria-hidden size={20} className="h-5 w-5" />
    </button>
  </div>
  );
  const choixDomaine = (
  <div role="radiogroup" aria-label="Domaine" className="barre-choix">
    {Object.entries(domaines).map(([cle, libelle]) => (
      <button
        key={cle}
        type="button"
        role="radio"
        className="puce"
        aria-checked={domaineAffiche === cle}
        disabled={reglagesBloques && domaineAffiche !== cle}
        onClick={() => setDomaine(cle)}
      >
        {libelle}
      </button>
    ))}
  </div>
  );
  const cadran = (
  <div className="cadran-anneau" data-etat={suspendu ? "suspendu" : enPausePomodoro && !enChrono ? "pause" : "travail"}>
    {bande && (
      <div className="orbe">
        {/* L'orbe respire pendant une séance ; au repos, image fixe (bande allumée toute la journée). */}
        <Reacteur ips={tourne ? 12 : 0} />
      </div>
    )}
    <svg viewBox="0 0 120 120" aria-hidden>
      <circle className="piste" cx="60" cy="60" r="54" />
      <circle
        className="progres"
        cx="60"
        cy="60"
        r="54"
        stroke={couleur}
        strokeDasharray={CIRCONFERENCE}
        strokeDashoffset={CIRCONFERENCE * (1 - Math.min(1, Math.max(0, part)))}
      />
    </svg>
    <div className="absolute inset-0 flex flex-col items-center justify-center gap-1 text-center">
      {!enChrono && (
        <span className="text-xs font-bold tracking-widest uppercase" style={{ color: couleur }}>
          {LIBELLE_PHASE[phase]}
        </span>
      )}
      <span role="timer" aria-live="off" aria-label={`${enChrono ? "Temps écoulé" : "Temps restant"} : ${texte}`} className="chiffres-cadran">
        {texte}
      </span>
      <span className="texte-doux max-w-[70%] truncate text-sm">{enChrono ? `Chrono · ${nomDomaine}` : nomDomaine}</span>
      {!enChrono && (
        <span className="mt-1 flex gap-1.5" role="img" aria-label={`Séance ${Math.min(pleines + (phase === "travail" ? 1 : 0), SEANCES_SERIE)} sur ${SEANCES_SERIE}`}>
          {Array.from({ length: SEANCES_SERIE }, (_, i) => (
            <span key={i} className="h-2 w-2 rounded-full border" style={{ borderColor: couleur, background: i < pleines ? couleur : "transparent" }} />
          ))}
        </span>
      )}
    </div>
  </div>
  );
  const boutons = (
  <div className="flex flex-wrap items-center justify-center gap-3">
    <button
      type="button"
      className="bouton bouton-principal flex min-w-44 items-center justify-center gap-2"
      disabled={envoi || (!enChrono && phase === "inactif" && Boolean(persoInvalide))}
      onClick={() => void actionPrincipale.faire()}
    >
      <Icone aria-hidden size={18} /> {actionPrincipale.libelle}
    </button>
    {!enChrono && enPausePomodoro && !(bande && phase === "pret") && (
      <button type="button" className="bouton flex items-center gap-2" disabled={envoi} onClick={() => agir("minuteur/passer")}>
        <SkipForward aria-hidden size={18} /> <span className="libelle">Passer la pause</span>
      </button>
    )}
    {((enChrono && (chronoActif || chronoEnPause)) || (!enChrono && minuteurActif)) && (
      <button
        type="button"
        className="bouton flex items-center gap-2"
        disabled={envoi}
        onClick={() => agir(enChrono ? "concentration/arreter" : "minuteur/arreter")}
      >
        <Square aria-hidden size={16} /> <span className="libelle">Arrêter</span>
      </button>
    )}
  </div>
  );
  const choixDuree = !enChrono && (
    <div role="radiogroup" aria-label="Durée" className="barre-choix">
      {([...Object.keys(PREREGLAGES), ...(bande ? [] : ["perso"])] as Prereglage[]).map((p) => (
        <button
          key={p}
          type="button"
          role="radio"
          className="puce"
          aria-checked={prereglage === p}
          disabled={minuteurActif && prereglage !== p}
          onClick={() => {
            setPrereglage(p);
            ecrireLocal("jarvis:prereglage", p);
          }}
        >
          {p === "perso" ? (
            "Perso"
          ) : (
            <>
              {PREREGLAGES[p][0]} min<span className="detail">pause {PREREGLAGES[p][1]}</span>
            </>
          )}
        </button>
      ))}
    </div>
  );
  const alerte = (erreur || persoInvalide) && (
    <p role="alert" className="text-sm" style={{ color: "var(--alerte)" }}>
      {erreur || persoInvalide}
    </p>
  );
  const annonceVocale = (
    <p className="sr-only" aria-live="polite">
      {annonce}
    </p>
  );
  const pleinEcran = plein && (
    <div className="plein-ecran" role="dialog" aria-modal="true" aria-label="Minuteur en plein écran" data-etat={suspendu ? "suspendu" : "actif"}>
      <button type="button" className="rond justify-self-start" aria-label="Quitter le plein écran" onClick={fermerPlein} autoFocus>
        <X aria-hidden size={20} />
      </button>
      <div className="flex flex-col items-center gap-3 self-center">
        <div className="chiffres" data-heures={secondes >= 3600 || undefined} aria-hidden>
          <span>{hautPlein}</span>
          <span>{basPlein}</span>
        </div>
        <span className="text-sm" style={{ color: "#77777f" }}>
          {enChrono ? `Chrono · ${nomDomaine}` : `${LIBELLE_PHASE[phase]} · ${nomDomaine}`}
        </span>
      </div>
      <button type="button" className="basculer" aria-label={actionPrincipale.libelle} disabled={envoi} onClick={() => void actionPrincipale.faire()}>
        <span>
          <Icone aria-hidden size={24} />
        </span>
      </button>
    </div>
  );

  if (carte) {
    return (
      <div className="chrono-carte">
        <div className="tete">
          <LienAnime href="/concentration" direction="gauche" className="nom flex items-center rounded-lg">
            Concentration
          </LienAnime>
          <select className="champ compact" aria-label="Domaine" value={domaineAffiche ?? ""} disabled={reglagesBloques} onChange={(e) => setDomaine(e.target.value)}>
            {Object.entries(domaines).map(([cle, libelle]) => (
              <option key={cle} value={cle}>
                {libelle}
              </option>
            ))}
          </select>
        </div>
        <div className="place-cadran">{cadran}</div>
        {boutons}
        {alerte}
        {annonceVocale}
        {pleinEcran}
      </div>
    );
  }

  if (bande) {
    return (
      <section aria-label="Concentration" className="chrono-bande">
        {cadran}
        <div className="reglages">
          {entete}
          {choixDomaine}
          {choixDuree}
          {(alerte || enChrono) && <div className="min-h-0 flex-1 text-sm">{alerte || <p className="texte-doux">{statut}</p>}</div>}
          {boutons}
        </div>
        {annonceVocale}
        {pleinEcran}
      </section>
    );
  }

  return (
    <section aria-label="Chrono" className="verre bloc flex flex-col items-center gap-4 p-4 md:p-6">
      {entete}

      {/* Les deux barres : domaine, puis durée (minuteur) */}
      <div className="flex w-full flex-col gap-2">
        {choixDomaine}
        {choixDuree}
        {!enChrono && prereglage === "perso" && !minuteurActif && (
          <div className="flex flex-wrap justify-center gap-3 pt-1">
            {(["travail", "pause"] as const).map((k) => (
              <label key={k} className="flex items-center gap-2 text-sm font-semibold whitespace-nowrap">
                {k === "travail" ? "Travail (min)" : "Pause (min)"}
                <input
                  className="champ compact w-20 text-center tabular-nums"
                  inputMode="numeric"
                  value={perso[k]}
                  aria-invalid={Boolean(persoInvalide)}
                  onChange={(e) => {
                    const v = { ...perso, [k]: e.target.value.replace(/\D/g, "").slice(0, 3) };
                    setPerso(v);
                    ecrireLocal("jarvis:perso", JSON.stringify(v));
                  }}
                />
              </label>
            ))}
          </div>
        )}
      </div>

      {/* Cadran : anneau de progression, grands chiffres fins */}
      {cadran}

      <p className="texte-doux text-center text-sm">{statut}</p>
      {annonceVocale}

      {/* Un seul bouton principal par état ; les autres en secondaire */}
      {boutons}
      {alerte}

      {/* Options : bruit blanc, pause longue, objectif lié */}
      <div className="flex w-full flex-wrap items-center justify-center gap-2 border-t pt-4" style={{ borderColor: "var(--bord-verre)" }}>
        <button type="button" className="puce" aria-pressed={bruit.actif} onClick={bruit.basculer} style={bruit.actif ? { borderColor: "var(--accent)", color: "var(--accent)" } : undefined}>
          {bruit.actif ? "Bruit blanc ✓" : "Bruit blanc"}
        </button>
        {!enChrono && (
          <label className="puce flex cursor-pointer items-center gap-2">
            <input type="checkbox" className="h-4 w-4 accent-[var(--accent)]" checked={pauseLongue} disabled={minuteurActif} onChange={(e) => setPauseLongue(e.target.checked)} />
            Pause longue toutes les 4 séances
          </label>
        )}
        <label className="flex items-center gap-2 text-sm">
          <span className="texte-doux">Objectif lié (facultatif)</span>
          <select className="champ compact max-w-48" value={objectifId} disabled={reglagesBloques} onChange={(e) => setObjectifId(e.target.value)}>
            <option value="">Aucun</option>
            {objectifs.map((o) => (
              <option key={o.id} value={o.id}>
                {o.titre}
              </option>
            ))}
          </select>
        </label>
      </div>
      <p className="texte-doux hidden text-xs md:block">Espace : démarrer ou mettre en pause · F : plein écran</p>

      {pleinEcran}
    </section>
  );
}

/** Calculs de la journée (Journee.tsx : bande du ScreenPad et accueil « Tableau de bord ») : purs, testés dans ecran.test.ts. */
import type { AgendaEvenements, CartesAccueil, PlanJour, Tache } from "@/lib/types";

const pad = (n: number) => String(n).padStart(2, "0");
export const isoJour = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
/** L'instant affiché : le jour et la minute depuis minuit. */
export type Instant = { jour: string; minute: number };
export const instantDe = (d: Date): Instant => ({ jour: isoJour(d), minute: d.getHours() * 60 + d.getMinutes() });
/** Minutes depuis minuit → « 17:40 ». */
export const heure = (min: number) => `${pad(Math.floor(min / 60))}:${pad(min % 60)}`;

/** 65 → « 1 h 05 », 40 → « 40 min ». */
export const duree = (min: number) => {
  const m = Math.max(0, Math.round(min));
  return m >= 60 ? `${Math.floor(m / 60)} h ${pad(m % 60)}` : `${m} min`;
};

/** « AI05 · Fiche réseau (2 h) » → matière, texte et durée, pour les ranger en colonnes. */
export function decouper(titre: string) {
  const [, uv = null, reste] = /^(?:([A-Z]{2}\d{2})\s*[·:-]\s*)?([\s\S]*)$/.exec(titre.trim())!;
  const [, texte, temps = null] = /^([\s\S]*?)(?:\s*\((\d+\s*(?:h|min)(?:\s*\d+)?)\))?$/.exec(reste)!;
  return { uv, texte: texte || titre, temps };
}

export type Moment = { titre: string; debut: number; fin: number; rdv: boolean; rang: number };

const enMinutes = (h: string) => Number(h.slice(0, 2)) * 60 + Number(h.slice(3, 5));

/**
 * Sessions du plan et rendez-vous du jour, triés, en minutes depuis minuit. Les sessions renvoyées
 * aussi par l'agenda (uid `jarvis-plan-…`) ne comptent qu'une fois. Un rendez-vous qui déborde du
 * jour est coupé à minuit. `rang` : 1 quand le moment en chevauche un autre du rang 0.
 */
export function momentsDuJour(plan: PlanJour | null, agenda: AgendaEvenements | null, jour: string): Moment[] {
  const sessions = (plan?.creneaux ?? []).map((c) => ({ titre: c.titre, debut: enMinutes(c.debut), fin: enMinutes(c.fin), rdv: false }));
  const rdv = (agenda?.evenements ?? [])
    .filter((e) => !e.journee && !e.uid.startsWith("jarvis-plan-") && e.debut.slice(0, 10) <= jour && e.fin.slice(0, 10) >= jour)
    .map((e) => ({
      titre: e.titre,
      debut: e.debut.slice(0, 10) < jour ? 0 : enMinutes(e.debut.slice(11)),
      fin: e.fin.slice(0, 10) > jour ? 1440 : enMinutes(e.fin.slice(11)),
      rdv: true,
    }));
  let occupe = 0;
  return [...sessions, ...rdv]
    .filter((m) => m.fin > m.debut)
    .sort((a, b) => a.debut - b.debut || b.fin - a.fin)
    .map((m) => {
      const rang = m.debut < occupe ? 1 : 0;
      if (rang === 0) occupe = m.fin;
      return { ...m, rang };
    });
}

/** Heures affichées par le ruban : 8 h à 22 h, élargies à la minute actuelle et aux moments. */
export function bornes(moments: Moment[], minute: number): [number, number] {
  const debut = Math.min(8 * 60, minute, ...moments.map((m) => m.debut));
  const fin = Math.max(22 * 60, minute, ...moments.map((m) => m.fin));
  return [Math.floor(debut / 60) * 60, Math.ceil(fin / 60) * 60];
}

/** Tâches ouvertes : celles du jour (et les urgentes sans date), et celles en retard, la plus
 * récente d'abord. En retard : seulement ce qui est important (devoir, priorité 1) ; le reste attend
 * dans « Pas faites » de la liste des tâches. Un examen passé n'est pas une tâche en retard. */
export function trierTaches(taches: Tache[], jour: string) {
  const ouvertes = taches.filter((t) => t.statut === "todo" || t.statut === "en_cours");
  const date = (t: Tache) => t.date_echeance?.slice(0, 10) ?? "";
  const priorite = (t: Tache) => t.priorite ?? 3;
  return {
    jour: ouvertes.filter((t) => (date(t) ? date(t) === jour : priorite(t) === 1)).sort((a, b) => priorite(a) - priorite(b)),
    retard: ouvertes
      .filter((t) => date(t) && date(t) < jour && t.important && t.genre !== "examen")
      .sort((a, b) => date(b).localeCompare(date(a)) || priorite(a) - priorite(b)),
  };
}

/** Échéances à venir (celles du jour sont dans les tâches), avec leur matière, lue dans le titre
 * quand la tâche n'est pas reliée à un cours. */
export function aVenir(devoirs: CartesAccueil["devoirs"]) {
  return devoirs
    .filter((d) => d.jours_restants > 0)
    .map((d) => {
      const uv = d.cours ?? /\b[A-Z]{2}\d{2}\b/.exec(d.titre)?.[0] ?? null;
      const texte = (uv ? d.titre.replace(uv, "") : d.titre).replace(/^[\s·:-]+/, "").replace(/\s+/g, " ").trim();
      return { id: d.id, uv, texte: texte.charAt(0).toUpperCase() + texte.slice(1), jours: d.jours_restants };
    });
}

/** Le moment en cours, sinon le suivant : heure et phrase. */
export function resumeAgenda(moments: Moment[], minute: number) {
  const enCours = moments.find((m) => m.debut <= minute && minute < m.fin);
  const suivant = moments.find((m) => m.debut > minute);
  const m = enCours ?? suivant;
  return {
    valeur: m ? heure(m.debut) : "Libre",
    detail: enCours
      ? `${decouper(enCours.titre).texte}, encore ${duree(enCours.fin - minute)}`
      : suivant
        ? `${decouper(suivant.titre).texte}, dans ${duree(suivant.debut - minute)}`
        : moments.length
          ? "ta journée est finie"
          : "rien de prévu aujourd'hui",
  };
}

"use client";

import { CalendarClock, CalendarDays, Check, ChevronLeft, ChevronRight, List, Plus, Trash2, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";

import BadgePriorite from "@/components/BadgePriorite";
import { horaire, touche } from "@/lib/agenda";
import { decaler } from "@/lib/dates";
import { appel, envoyer, ErreurApi } from "@/lib/client";
import type { AgendaEvenements, Evenement, Tache } from "@/lib/types";

// ─── Dates ────────────────────────────────────────────────────────────────────

/** Aujourd'hui (AAAA-MM-JJ) dans le fuseau de l'appareil. */
const aujourdhui = () => new Intl.DateTimeFormat("en-CA").format(new Date());

const fmt = (iso: string, options: Intl.DateTimeFormatOptions) =>
  new Intl.DateTimeFormat("fr-FR", { ...options, timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`));

/** « Aujourd'hui », « Demain », « Hier », « Lundi » (dans la semaine), sinon « 12 janv. ». */
function dateRelative(iso: string, jour = aujourdhui()): string {
  const ecart = Math.round((Date.parse(`${iso}T00:00:00Z`) - Date.parse(`${jour}T00:00:00Z`)) / 86_400_000);
  if (ecart === 0) return "Aujourd'hui";
  if (ecart === 1) return "Demain";
  if (ecart === -1) return "Hier";
  if (ecart > 1 && ecart < 7) {
    const j = fmt(iso, { weekday: "long" });
    return j[0].toUpperCase() + j.slice(1);
  }
  return fmt(iso, { day: "numeric", month: "short", ...(iso.slice(0, 4) !== jour.slice(0, 4) ? { year: "numeric" } : {}) });
}

/** Prochain lundi (jamais aujourd'hui). */
const lundiProchain = (jour: string) => {
  const j = new Date(`${jour}T00:00:00Z`).getUTCDay(); // 0 = dimanche
  return decaler(jour, ((8 - j) % 7) || 7);
};

const echeance = (t: Tache) => t.date_echeance?.slice(0, 10) ?? null;
/** Tâches datées, rangées par échéance (AAAA-MM-JJ). */
function grouperParDate(taches: Tache[]): Record<string, Tache[]> {
  const groupes: Record<string, Tache[]> = {};
  for (const t of taches) {
    const d = echeance(t);
    if (d) (groupes[d] ??= []).push(t);
  }
  return groupes;
}
const ouverte = (t: Tache) => t.statut === "todo" || t.statut === "en_cours";

// ─── Case ronde ───────────────────────────────────────────────────────────────

/** Case à cocher ronde (vraie case native : clavier, lecteur d'écran et étiquette gardés). */
export function CaseRonde({ id, coche, libelle, changer }: { id: string; coche: boolean; libelle: string; changer: (fait: boolean) => void }) {
  return (
    <span className="relative grid size-6 shrink-0 place-items-center pointer-coarse:size-7">
      <input
        type="checkbox"
        id={id}
        aria-label={libelle}
        checked={coche}
        onChange={(e) => changer(e.target.checked)}
        className="peer size-full cursor-pointer appearance-none rounded-full border-2 border-[var(--texte-doux)] transition-colors duration-200 hover:border-[var(--accent)] checked:border-[var(--accent)] checked:bg-[var(--accent)]"
      />
      <Check aria-hidden size={14} strokeWidth={3} className="pointer-events-none absolute scale-50 text-[var(--sur-accent)] opacity-0 transition duration-200 peer-checked:scale-100 peer-checked:opacity-100" />
    </span>
  );
}

// ─── Saisie rapide ────────────────────────────────────────────────────────────

type Reperage = { texte: string; date: string | null; debut: number | null; fin: number | null };

/**
 * Champ d'ajout rapide : la date écrite en français (« demain », « lundi », « dans 2 jours »,
 * « le 12/01 ») est reconnue pendant la frappe (même analyse que la note du jour, côté API),
 * surlignée dans le texte et montrée en badge modifiable. À l'ajout, elle quitte le titre.
 */
function SaisieRapide({ id, dateImposee, ajouter }: { id: string; dateImposee?: string; ajouter: (titre: string, date: string | null) => Promise<boolean> }) {
  const [texte, setTexte] = useState("");
  const [reperage, setReperage] = useState<Reperage | null>(null);
  // undefined : date reconnue (ou imposée) ; null : retirée à la main ; chaîne : choisie à la main.
  const [manuelle, setManuelle] = useState<string | null | undefined>(undefined);
  const [defilement, setDefilement] = useState(0);
  const champ = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!texte.trim()) return setReperage(null);
    let perime = false;
    const minuteur = setTimeout(async () => {
      try {
        const r = await appel<Omit<Reperage, "texte">>(`cerveau/date?texte=${encodeURIComponent(texte)}&ref=${aujourdhui()}`);
        if (!perime) setReperage({ texte, ...r });
      } catch {
        if (!perime) setReperage(null); // l'ajout reste possible sans reconnaissance
      }
    }, 120);
    return () => {
      perime = true;
      clearTimeout(minuteur);
    };
  }, [texte]);

  // Le surlignage ne vaut que pour le texte analysé (la réponse peut arriver après une frappe).
  const reconnue = reperage && reperage.texte === texte && reperage.date && reperage.debut !== null && reperage.fin !== null ? reperage : null;
  const date = manuelle !== undefined ? manuelle : (reconnue?.date ?? dateImposee ?? null);
  const surligner = manuelle === undefined && reconnue;

  async function envoyer(e: React.FormEvent) {
    e.preventDefault();
    const titre = (surligner ? texte.slice(0, reconnue.debut!) + " " + texte.slice(reconnue.fin!) : texte).replace(/\s+/g, " ").trim();
    if (!titre) return;
    if (await ajouter(titre, date)) {
      setTexte("");
      setManuelle(undefined);
      setReperage(null);
      champ.current?.focus();
    }
  }

  return (
    <form onSubmit={envoyer} className="flex flex-col gap-2">
      <div className="flex gap-2">
        <div className="relative min-w-0 flex-1 rounded-[10px] bg-[var(--verre)]">
          {/* Miroir du texte derrière le champ : seule la date reconnue y est visible (surlignée). */}
          <div aria-hidden className="pointer-events-none absolute inset-0 overflow-hidden rounded-[10px] border border-transparent px-[14px] py-[10px] text-base whitespace-pre text-transparent">
            <div style={{ transform: `translateX(${-defilement}px)` }}>
              {surligner ? (
                <>
                  {texte.slice(0, reconnue.debut!)}
                  <mark className="rounded bg-[color-mix(in_srgb,var(--accent)_30%,transparent)] text-transparent">{texte.slice(reconnue.debut!, reconnue.fin!)}</mark>
                  {texte.slice(reconnue.fin!)}
                </>
              ) : (
                texte
              )}
            </div>
          </div>
          <label htmlFor={id} className="sr-only">
            Nouvelle tâche
          </label>
          <input
            ref={champ}
            id={id}
            className="champ relative !bg-transparent text-base"
            placeholder="Nouvelle tâche… ex. « réviser le TD demain »"
            autoComplete="off"
            value={texte}
            maxLength={200}
            onChange={(e) => setTexte(e.target.value)}
            onScroll={(e) => setDefilement(e.currentTarget.scrollLeft)}
            onKeyUp={(e) => setDefilement(e.currentTarget.scrollLeft)}
          />
        </div>
        <button type="submit" className="bouton bouton-principal shrink-0 !px-3" aria-label="Ajouter la tâche">
          <Plus aria-hidden size={18} />
        </button>
      </div>
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <BadgeDate date={date} changer={(d) => setManuelle(d)} libelle="Échéance de la nouvelle tâche" />
        {date && (
          <button type="button" className="texte-doux grid place-items-center rounded-full p-1 hover:text-[var(--alerte)] pointer-coarse:size-11" aria-label="Retirer l'échéance" onClick={() => setManuelle(null)}>
            <X aria-hidden size={15} />
          </button>
        )}
        {surligner && <span className="texte-doux text-xs">reconnue dans le texte</span>}
      </div>
    </form>
  );
}

/** Badge d'échéance : toucher ouvre le sélecteur de date natif (champ transparent par-dessus). */
function BadgeDate({ date, changer, libelle }: { date: string | null; changer: (d: string | null) => void; libelle: string }) {
  return (
    <span className="relative inline-flex min-h-9 items-center gap-1.5 rounded-full border border-[var(--bord-verre)] px-3 font-semibold pointer-coarse:min-h-11" style={{ color: date ? "var(--accent)" : "var(--texte-doux)" }}>
      <CalendarDays aria-hidden size={15} />
      {date ? dateRelative(date) : "Date"}
      <input
        type="date"
        aria-label={libelle}
        className="absolute -inset-px cursor-pointer text-base opacity-0"
        value={date ?? ""}
        onChange={(e) => changer(e.target.value || null)}
        onClick={(e) => {
          try {
            e.currentTarget.showPicker();
          } catch {
            /* navigateur sans showPicker : le champ s'ouvre de lui-même */
          }
        }}
      />
    </span>
  );
}

// ─── Liste et calendrier ──────────────────────────────────────────────────────

/**
 * Tâches hors objectif (celles de la note du jour et celles ajoutées ici), en deux vues :
 * - Liste : En retard (devoirs et priorités 1), Aujourd'hui, Prochainement (par jour), Sans date, puis,
 *   repliées, Pas faites (le reste du passé, sans alerte) et Terminées ;
 * - Calendrier : le mois, un point par jour chargé ; un jour choisi montre ses tâches et
 *   permet d'en ajouter une à cette date.
 * `version` change quand une tâche arrive d'ailleurs (validation dans la note) : on recharge.
 * `calendrier={false}` : liste seule (la page Objectifs a sa semaine au-dessus) ; `colonnes` : la
 * liste en trois colonnes sur tablette et ordinateur ; `surChangement` : prévenu après chaque action.
 */
export default function TachesJour({
  version = 0,
  vueInitiale = "liste",
  grand = false,
  calendrier = true,
  colonnes = false,
  surChangement,
}: {
  version?: number;
  vueInitiale?: "liste" | "calendrier";
  grand?: boolean;
  calendrier?: boolean;
  colonnes?: boolean;
  surChangement?: () => void;
}) {
  const [taches, setTaches] = useState<Tache[] | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [vue, setVue] = useState<"liste" | "calendrier">(calendrier ? vueInitiale : "liste");
  const [finissantes, setFinissantes] = useState<Set<number>>(new Set());
  const [supprimee, setSupprimee] = useState<Tache | null>(null);
  const minuteur = useRef<ReturnType<typeof setTimeout> | null>(null);
  const jour = aujourdhui();

  // Génération : chaque changement local la fait avancer ; un rechargement lancé avant (par une
  // action précédente) est ignoré, sinon il effacerait une case cochée entre-temps.
  const generation = useRef(0);
  const charger = async () => {
    const g = generation.current;
    const r = await appel<{ taches: Tache[] }>("taches");
    if (g === generation.current) setTaches(r.taches);
  };
  const modifierLocalement = (f: (l: Tache[]) => Tache[]) => {
    generation.current += 1;
    setTaches((l) => (l ? f(l) : l));
  };
  useEffect(() => {
    void charger().catch((e) => setErreur(e instanceof ErreurApi ? e.message : "Erreur inattendue."));
  }, [version]);
  useEffect(() => () => void (minuteur.current && clearTimeout(minuteur.current)), []);

  async function agir(action: () => Promise<unknown>) {
    setErreur(null);
    try {
      await action();
      await charger();
      surChangement?.();
      return true;
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : "Erreur inattendue.");
      await charger().catch(() => {});
      return false;
    }
  }

  function cocher(t: Tache, fait: boolean) {
    modifierLocalement((l) => l.map((x) => (x.id === t.id ? { ...x, statut: fait ? "fait" : "todo" } : x)));
    if (fait) {
      // Retour visuel : la tâche reste un instant à sa place, cochée et barrée, puis rejoint « Terminées ».
      setFinissantes((s) => new Set(s).add(t.id));
      setTimeout(() => setFinissantes((s) => ((s = new Set(s)), s.delete(t.id), s)), 700);
    }
    void agir(() => envoyer(`taches/${t.id}`, "PATCH", { fait }));
  }

  function reporter(t: Tache, date: string | null) {
    modifierLocalement((l) => l.map((x) => (x.id === t.id ? { ...x, date_echeance: date } : x)));
    void agir(() => envoyer(`taches/${t.id}`, "PATCH", { date_echeance: date }));
  }

  function supprimer(t: Tache) {
    modifierLocalement((l) => l.filter((x) => x.id !== t.id));
    setSupprimee(t);
    if (minuteur.current) clearTimeout(minuteur.current);
    minuteur.current = setTimeout(() => setSupprimee(null), 8000);
    void agir(() => envoyer(`taches/${t.id}`, "DELETE"));
  }

  function annulerSuppression() {
    if (!supprimee) return;
    const t = supprimee;
    setSupprimee(null);
    void agir(() => envoyer(`taches/${t.id}`, "PATCH", { fait: t.statut === "fait" }));
  }

  const ajouter = (titre: string, date: string | null) => agir(() => envoyer("taches", "POST", { titre, date_echeance: date }));

  const actions = { cocher, reporter, supprimer, jour, compacte: colonnes };
  const enCours = (t: Tache) => ouverte(t) || finissantes.has(t.id);

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0 flex-1 basis-44">
          <h2 id="titre-taches-libres" className="text-xs font-bold tracking-widest uppercase texte-doux">
            Tâches
          </h2>
          <p className="texte-doux text-xs">Hors objectif : note du jour, devoirs, examens et celles ajoutées ici.</p>
        </div>
        {calendrier && (
        <div className="flex max-w-full shrink-0 flex-wrap rounded-xl border border-[var(--bord-verre)] p-0.5" role="group" aria-label="Vue des tâches">
          {(
            [
              ["liste", "Liste", List],
              ["calendrier", "Calendrier", CalendarDays],
            ] as const
          ).map(([cle, libelle, Icone]) => (
            <button
              key={cle}
              type="button"
              aria-pressed={vue === cle}
              onClick={() => setVue(cle)}
              className={`compact flex min-h-9 items-center gap-1.5 rounded-[10px] px-3 text-sm font-semibold pointer-coarse:min-h-11 ${vue === cle ? "bg-[var(--accent)] text-[var(--sur-accent)]" : "texte-doux"}`}
            >
              <Icone aria-hidden size={15} /> {libelle}
            </button>
          ))}
        </div>
        )}
      </div>

      {taches === null && !erreur && <p className="texte-doux text-sm">Chargement…</p>}

      {taches && vue === "liste" && (
        <>
          <SaisieRapide id="nouvelle-tache-libres" ajouter={ajouter} />
          <VueListe taches={taches} enCours={enCours} finissantes={finissantes} colonnes={colonnes} {...actions} />
        </>
      )}
      {taches && vue === "calendrier" && <VueCalendrier taches={taches} enCours={enCours} finissantes={finissantes} ajouter={ajouter} grand={grand} {...actions} />}

      {supprimee && (
        <p role="status" className="flex items-center justify-between gap-2 rounded-xl bg-[var(--verre-fort)] px-3 py-2 text-sm">
          <span className="truncate">« {supprimee.titre} » supprimée.</span>
          <button type="button" className="font-bold text-[var(--accent)] hover:underline pointer-coarse:min-h-11" onClick={annulerSuppression}>
            Annuler
          </button>
        </p>
      )}
      {erreur && (
        <p role="alert" className="text-sm" style={{ color: "var(--alerte)" }}>
          {erreur}
        </p>
      )}
    </div>
  );
}

type Actions = {
  cocher: (t: Tache, fait: boolean) => void;
  reporter: (t: Tache, date: string | null) => void;
  supprimer: (t: Tache) => void;
  jour: string;
  compacte?: boolean; // colonnes étroites : « Reporter » en icône
};
type PropsVue = Actions & { taches: Tache[]; enCours: (t: Tache) => boolean; finissantes: Set<number> };

function VueListe({ taches, enCours, finissantes, colonnes = false, ...actions }: PropsVue & { colonnes?: boolean }) {
  const { jour } = actions;
  const ouvertes = taches.filter(enCours);
  const passees = ouvertes.filter((t) => echeance(t) && echeance(t)! < jour);
  const enRetard = passees.filter((t) => t.important);
  const pasFaites = passees.filter((t) => !t.important); // repliées, sans alerte
  const duJour = ouvertes.filter((t) => echeance(t) === jour);
  const plusTard = ouvertes.filter((t) => echeance(t) && echeance(t)! > jour);
  const sansDate = ouvertes.filter((t) => !echeance(t));
  const terminees = taches.filter((t) => !enCours(t) && t.statut === "fait");
  const parJour = Object.entries(grouperParDate(plusTard)).sort(([a], [b]) => a.localeCompare(b));

  if (ouvertes.length + terminees.length === 0) return <p className="texte-doux text-sm">Aucune tâche. Ajoute la première ci-dessus.</p>;
  // Trois colonnes (tablette, ordinateur) : ce qui presse, ce qui vient, le reste. Une seule au téléphone.
  const col = (contenu: React.ReactNode) => (colonnes ? <div className="flex min-w-0 flex-col gap-4">{contenu}</div> : contenu);
  return (
    <div className={colonnes ? "grid grid-cols-1 gap-x-6 gap-y-4 md:grid-cols-3" : "flex flex-col gap-4"}>
      {col(
        <>
          {enRetard.length > 0 && <Groupe titre="En retard" couleur="var(--alerte)" taches={enRetard} finissantes={finissantes} {...actions} retard />}
          <Groupe titre="Aujourd'hui" taches={duJour} finissantes={finissantes} {...actions} vide="Rien de prévu aujourd'hui." />
        </>,
      )}
      {col(
        <>
      {colonnes && parJour.length === 0 && (
        <section aria-label="Prochainement" className="flex flex-col gap-1">
          <h3 className="text-sm font-extrabold">Prochainement</h3>
          <p className="texte-doux text-sm">Rien de daté plus tard.</p>
        </section>
      )}
      {parJour.length > 0 && (
        <section aria-label="Prochainement" className="flex flex-col gap-3">
          <h3 className="text-sm font-extrabold">Prochainement</h3>
          {parJour.map(([date, liste]) => (
            <Groupe key={date} titre={`${dateRelative(date, jour)} · ${fmt(date, { weekday: "short", day: "numeric", month: "short" })}`} sous taches={liste} finissantes={finissantes} {...actions} sansDateVisible />
          ))}
        </section>
      )}
        </>,
      )}
      {col(
        <>
          {sansDate.length > 0 && <Groupe titre="Sans date" taches={sansDate} finissantes={finissantes} {...actions} />}
          {pasFaites.length > 0 && (
            <details>
              <summary className="cursor-pointer text-sm font-extrabold texte-doux">Pas faites ({pasFaites.length})</summary>
              <Groupe titre="Pas faites" cache taches={pasFaites} finissantes={finissantes} {...actions} />
            </details>
          )}
          {terminees.length > 0 && (
            <details className="group/term">
              <summary className="cursor-pointer text-sm font-extrabold texte-doux">Terminées ({terminees.length})</summary>
              <Groupe titre="Terminées" cache taches={terminees} finissantes={finissantes} {...actions} />
            </details>
          )}
        </>,
      )}
    </div>
  );
}

function Groupe({
  titre,
  taches,
  couleur,
  vide,
  retard,
  sous,
  cache,
  sansDateVisible,
  finissantes,
  ...actions
}: Actions & { titre: string; taches: Tache[]; finissantes: Set<number>; couleur?: string; vide?: string; retard?: boolean; sous?: boolean; cache?: boolean; sansDateVisible?: boolean }) {
  return (
    <section aria-label={titre} className="flex flex-col gap-1">
      {!cache && (
        <h3 className={`${sous ? "text-xs font-bold texte-doux" : "text-sm font-extrabold"}`} style={couleur ? { color: couleur } : undefined}>
          {titre}
          {!sous && taches.length > 0 && <span className="texte-doux ml-1.5 font-semibold tabular-nums">{taches.length}</span>}
        </h3>
      )}
      {taches.length === 0 ? (
        vide && <p className="texte-doux text-sm">{vide}</p>
      ) : (
        <ul className="flex flex-col" aria-label={titre}>
          {taches.map((t) => (
            <LigneTache key={t.id} t={t} retard={retard} finissante={finissantes.has(t.id)} masquerDate={sansDateVisible} {...actions} />
          ))}
        </ul>
      )}
    </section>
  );
}

function LigneTache({ t, retard, finissante, masquerDate, cocher, reporter, supprimer, jour, compacte }: Actions & { t: Tache; retard?: boolean; finissante: boolean; masquerDate?: boolean }) {
  const [choix, setChoix] = useState(false);
  const fait = t.statut === "fait";
  const d = echeance(t);
  const choisir = (date: string | null) => {
    setChoix(false);
    reporter(t, date);
  };
  return (
    <li className={`flex flex-col rounded-xl px-2 py-1.5 transition-opacity duration-500 hover:bg-[var(--verre)] ${finissante ? "opacity-60" : ""}`}>
      <div className="flex items-center gap-3">
        <CaseRonde id={`tache-${t.id}`} coche={fait} libelle={t.titre} changer={(f) => cocher(t, f)} />
        <label htmlFor={`tache-${t.id}`} className="flex min-w-0 flex-1 cursor-pointer flex-col justify-center py-1 pointer-coarse:min-h-11">
          <span className={`text-sm transition-colors duration-300 ${fait ? "texte-doux line-through" : ""}`}>
            <BadgePriorite priorite={t.priorite} />{" "}
            {t.genre && <BadgeEcole t={t} />}
            {t.titre}
          </span>
          {d && !masquerDate && (
            <span className="text-xs tabular-nums" style={{ color: retard && t.important ? "var(--alerte)" : "var(--texte-doux)" }}>
              {dateRelative(d, jour)}
            </span>
          )}
        </label>
        {!fait &&
          (compacte ? (
            <button type="button" className="texte-doux grid shrink-0 place-items-center rounded-lg p-1 hover:text-[var(--accent)] pointer-coarse:size-11" aria-expanded={choix} aria-label={`Reporter « ${t.titre} »`} title="Reporter" onClick={() => setChoix(!choix)}>
              <CalendarClock aria-hidden size={16} />
            </button>
          ) : (
            <button type="button" className="bouton compact !min-h-9 !px-2.5 text-xs pointer-coarse:!min-h-11" aria-expanded={choix} aria-label={`Reporter « ${t.titre} »`} onClick={() => setChoix(!choix)}>
              Reporter
            </button>
          ))}
        <button type="button" className="texte-doux grid shrink-0 place-items-center rounded-lg p-1 hover:text-[var(--alerte)] pointer-coarse:size-11" aria-label={`Supprimer « ${t.titre} »`} onClick={() => supprimer(t)}>
          <Trash2 aria-hidden size={16} />
        </button>
      </div>
      {choix && (
        <div className="flex flex-wrap items-center gap-2 py-2 pl-9" role="group" aria-label={`Nouvelle date pour « ${t.titre} »`}>
          {(
            [
              ["Aujourd'hui", jour],
              ["Demain", decaler(jour, 1)],
              ["Lundi prochain", lundiProchain(jour)],
            ] as const
          ).map(([libelle, date]) => (
            <button key={libelle} type="button" className="bouton compact !min-h-9 !px-3 text-xs pointer-coarse:!min-h-11" onClick={() => choisir(date)}>
              {libelle}
            </button>
          ))}
          <BadgeDate date={null} changer={(date) => date && choisir(date)} libelle={`Autre date pour « ${t.titre} »`} />
          {d && (
            <button type="button" className="texte-doux text-xs hover:underline pointer-coarse:min-h-11" onClick={() => choisir(null)}>
              Sans date
            </button>
          )}
        </div>
      )}
    </li>
  );
}

const JOURS_COURTS = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."];

const COULEUR_GENRE = { examen: "var(--alerte)", devoir: "#3f78b8" } as const; // devoir en bleu : distinct de l'accent des tâches
// Texte du badge : blanc sur le bleu, --sur-alerte sur --alerte (foncé en mode sombre : contraste AA).
const TEXTE_GENRE = { examen: "var(--sur-alerte)", devoir: "#ffffff" } as const;

/** « Examen · AI03 » devant le titre d'un devoir ou d'un examen. */
function BadgeEcole({ t }: { t: Tache }) {
  if (!t.genre) return null;
  return (
    <span className="mr-1.5 inline-block rounded-md px-1.5 py-px align-[1px] text-[11px] font-bold" style={{ background: COULEUR_GENRE[t.genre], color: TEXTE_GENRE[t.genre] }}>
      {t.genre === "examen" ? "Examen" : "Devoir"}
      {t.cours ? ` · ${t.cours}` : ""}
    </span>
  );
}

/**
 * Mois et jour choisi. `grand` (page Agenda) : sur écran large, chaque case montre ses rendez-vous,
 * examens, devoirs et tâches en toutes lettres, pour voir d'un coup d'œil le travail du mois ;
 * sur téléphone, des points comme dans la vue compacte.
 */
function VueCalendrier({ taches, enCours, finissantes, ajouter, grand = false, ...actions }: PropsVue & { ajouter: (titre: string, date: string | null) => Promise<boolean>; grand?: boolean }) {
  const { jour } = actions;
  const [choisi, setChoisi] = useState(jour);
  const [mois, setMois] = useState(jour.slice(0, 7)); // AAAA-MM affiché

  const parJour = useMemo(() => grouperParDate(taches), [taches]);
  const [agenda, setAgenda] = useState<AgendaEvenements | null>(null);
  // Grille du lundi précédant le 1er au dimanche suivant la fin du mois.
  const cases = useMemo(() => {
    const premier = `${mois}-01`;
    const decalage = (new Date(`${premier}T00:00:00Z`).getUTCDay() + 6) % 7;
    const debut = decaler(premier, -decalage);
    const fin = decaler(`${decaler(premier, 32).slice(0, 7)}-01`, -1);
    const n = Math.ceil((decalage + Number(fin.slice(8))) / 7) * 7;
    return Array.from({ length: n }, (_, i) => decaler(debut, i));
  }, [mois]);
  // Rendez-vous de l'agenda (Radicale) sur toute la grille affichée ; rien si l'agenda n'est pas activé.
  useEffect(() => {
    let perime = false;
    appel<AgendaEvenements>(`agenda/evenements?debut=${cases[0]}&fin=${cases[cases.length - 1]}`)
      .then((r) => !perime && setAgenda(r))
      .catch(() => !perime && setAgenda(null));
    return () => {
      perime = true;
    };
  }, [cases]);
  const rdv = (d: string): Evenement[] => agenda?.evenements.filter((e) => touche(e, d)) ?? [];
  const changerMois = (delta: number) => {
    const [a, m] = mois.split("-").map(Number);
    const d = new Date(Date.UTC(a, m - 1 + delta, 1));
    setMois(d.toISOString().slice(0, 7));
  };
  const duChoisi = parJour[choisi] ?? [];
  const ouvertesDuChoisi = duChoisi.filter(enCours);
  const faitesDuChoisi = duChoisi.filter((t) => !enCours(t) && t.statut === "fait");

  return (
    <div className={`grid grid-cols-1 gap-4 ${grand ? "" : "lg:grid-cols-[minmax(0,20rem)_minmax(0,1fr)]"}`}>
      <div className="flex flex-col gap-2">
        <div className="flex items-center justify-between">
          <button type="button" className="bouton compact !px-2 pointer-coarse:min-w-11" aria-label="Mois précédent" onClick={() => changerMois(-1)}>
            <ChevronLeft aria-hidden size={18} />
          </button>
          <p className="font-extrabold first-letter:uppercase" aria-live="polite">
            {fmt(`${mois}-01`, { month: "long", year: "numeric" })}
          </p>
          <button type="button" className="bouton compact !px-2 pointer-coarse:min-w-11" aria-label="Mois suivant" onClick={() => changerMois(1)}>
            <ChevronRight aria-hidden size={18} />
          </button>
        </div>
        {grand && (
          <p className="texte-doux flex flex-wrap gap-x-4 gap-y-1 text-xs" aria-hidden>
            {(
              [
                ["Rendez-vous", "var(--ok)"],
                ["Examen", COULEUR_GENRE.examen],
                ["Devoir", COULEUR_GENRE.devoir],
                ["Tâche", "var(--accent)"],
              ] as const
            ).map(([l, c]) => (
              <span key={l} className="flex items-center gap-1.5">
                <span className="size-2.5 rounded-sm" style={{ background: c }} />
                {l}
              </span>
            ))}
          </p>
        )}
        <div className="grid grid-cols-7 gap-0.5 text-center text-sm sm:gap-1" role="group" aria-label="Calendrier des tâches">
          {JOURS_COURTS.map((j) => (
            <span key={j} aria-hidden className="texte-doux pb-1 text-xs font-semibold">
              {j}
            </span>
          ))}
          {cases.map((d) => {
            const ouvertes = (parJour[d] ?? []).filter(ouverte);
            const n = ouvertes.length;
            const r = rdv(d).length;
            const actif = d === choisi;
            const horsMois = d.slice(0, 7) !== mois;
            return (
              <button
                key={d}
                type="button"
                aria-pressed={actif}
                aria-label={`${fmt(d, { weekday: "long", day: "numeric", month: "long" })} : ${n ? `${n} tâche${n > 1 ? "s" : ""}` : "aucune tâche"}${r ? `, ${r} rendez-vous` : ""}`}
                onClick={() => {
                  setChoisi(d);
                  if (horsMois) setMois(d.slice(0, 7));
                }}
                className={`flex flex-col items-center gap-0.5 rounded-xl tabular-nums transition-colors ${grand ? "aspect-square justify-center sm:aspect-auto sm:min-h-28 sm:items-stretch sm:justify-start sm:border sm:border-[var(--bord-verre)] sm:p-1.5 sm:text-left" : "aspect-square justify-center"} ${actif ? "bg-[var(--accent)] font-extrabold text-[var(--sur-accent)]" : "hover:bg-[var(--verre)]"} ${horsMois && !actif ? "texte-doux" : ""} ${d === jour && !actif ? "ring-2 ring-[var(--accent)]" : ""}`}
              >
                <span className={grand ? "sm:text-xs sm:font-bold" : ""}>{Number(d.slice(8))}</span>
                {grand && <ApercuJour rdv={rdv(d)} taches={ouvertes} actif={actif} />}
                <span aria-hidden className={`flex h-1.5 gap-0.5 ${grand ? "sm:hidden" : ""}`}>
                  {Array.from({ length: Math.min(r, 2) }, (_, i) => (
                    <span key={`r${i}`} className={`size-1.5 rounded-sm ${actif ? "bg-[var(--sur-accent)]" : "bg-[var(--ok)]"}`} />
                  ))}
                  {ouvertes.slice(0, 3 - Math.min(r, 2)).map((t) => (
                    <span
                      key={t.id}
                      className={`size-1.5 rounded-full ${actif ? "bg-[var(--sur-accent)]" : t.genre ? "" : d < jour && t.important ? "bg-[var(--alerte)]" : "bg-[var(--accent)]"}`}
                      style={!actif && t.genre ? { background: COULEUR_GENRE[t.genre] } : undefined}
                    />
                  ))}
                </span>
              </button>
            );
          })}
        </div>
      </div>
      <section aria-label={`Tâches du ${fmt(choisi, { weekday: "long", day: "numeric", month: "long" })}`} className="flex flex-col gap-3">
        <h3 className="font-extrabold first-letter:uppercase">
          {dateRelative(choisi, jour)}
          {["Aujourd'hui", "Demain", "Hier"].includes(dateRelative(choisi, jour)) && <span className="texte-doux ml-2 text-sm font-semibold">{fmt(choisi, { weekday: "long", day: "numeric", month: "long" })}</span>}
        </h3>
        {agenda?.erreur && (
          <p className="text-sm" style={{ color: "var(--attention)" }}>
            Agenda injoignable : les rendez-vous ne s&apos;affichent pas.
          </p>
        )}
        {rdv(choisi).length > 0 && <ListeRendezVous evenements={rdv(choisi)} jour={choisi} />}
        <SaisieRapide key={choisi} id="nouvelle-tache-calendrier" dateImposee={choisi} ajouter={ajouter} />
        {ouvertesDuChoisi.length + faitesDuChoisi.length === 0 ? (
          <p className="texte-doux text-sm">Aucune tâche ce jour-là.</p>
        ) : (
          <Groupe titre="Ce jour-là" cache taches={[...ouvertesDuChoisi, ...faitesDuChoisi]} finissantes={finissantes} retard={choisi < jour} sansDateVisible {...actions} />
        )}
      </section>
    </div>
  );
}

/** Contenu d'une case du grand calendrier (écran large) : 4 lignes au plus, puis « +n ». */
function ApercuJour({ rdv, taches, actif }: { rdv: Evenement[]; taches: Tache[]; actif: boolean }) {
  const ordre = (t: Tache) => (t.genre === "examen" ? 0 : t.genre === "devoir" ? 1 : 2);
  const lignes = [
    ...rdv.map((e) => ({ cle: `r${e.uid}`, texte: `${e.journee ? "" : e.debut.slice(11, 16) + " "}${e.titre}`, couleur: "var(--ok)" })),
    ...[...taches].sort((a, b) => ordre(a) - ordre(b)).map((t) => ({ cle: `t${t.id}`, texte: t.cours && !t.titre.toUpperCase().startsWith(t.cours.toUpperCase()) ? `${t.cours} · ${t.titre}` : t.titre, couleur: t.genre ? COULEUR_GENRE[t.genre] : "var(--accent)" })),
  ];
  const max = 4;
  return (
    <span aria-hidden className="hidden min-w-0 flex-col gap-0.5 sm:flex" style={{ fontFamily: "var(--font-geist-sans), system-ui, sans-serif" }}>
      {lignes.slice(0, lignes.length > max ? max - 1 : max).map((l) => (
        <span key={l.cle} className={`truncate rounded px-1 text-[11px] leading-4 font-semibold ${actif ? "bg-[var(--sur-accent)]/20" : ""}`} style={{ borderLeft: `3px solid ${l.couleur}` }}>
          {l.texte}
        </span>
      ))}
      {lignes.length > max && <span className="px-1 text-[11px] font-semibold opacity-75">+{lignes.length - max + 1} autres</span>}
    </span>
  );
}

/** Rendez-vous d'un jour (agenda Radicale), avec l'horaire et le lieu. */
export function ListeRendezVous({ evenements, jour, compact }: { evenements: Evenement[]; jour: string; compact?: boolean }) {
  return (
    <ul className={`flex ${compact ? "flex-wrap gap-2" : "flex-col gap-1"}`} aria-label="Rendez-vous">
      {evenements.map((e) => (
        <li
          key={`${e.uid}-${e.debut}`}
          className={`flex min-w-0 items-baseline gap-2 rounded-xl border-l-4 border-[var(--ok)] bg-[var(--verre)] px-3 py-1.5 text-sm ${compact ? "max-w-full" : ""}`}
        >
          <span className="shrink-0 font-bold tabular-nums">{horaire(e, jour)}</span>
          <span className="min-w-0 truncate">{e.titre}</span>
          {e.lieu && !compact && <span className="texte-doux min-w-0 truncate text-xs">{e.lieu}</span>}
        </li>
      ))}
    </ul>
  );
}

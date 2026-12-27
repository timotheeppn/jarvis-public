"use client";

import { CalendarDays, CalendarRange, ChevronDown, Plus, Trash2, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import MiniCourbe from "@/components/MiniCourbe";
import NoteDuJour from "@/components/NoteDuJour";
import PlanDuJour from "@/components/PlanDuJour";
import SemaineAgenda from "@/components/SemaineAgenda";
import TachesJour, { CaseRonde } from "@/components/TachesJour";
import type { EtatNote } from "@/lib/cerveau";
import { appel, envoyer, ErreurApi } from "@/lib/client";
import type { EtatObjectif, ListeObjectifs, MesureObjectif, Objectif, Tache } from "@/lib/types";

// Mesures automatiques proposées : la cible s'exprime en séances ou en heures (convertie en minutes).
const MESURES: { code: MesureObjectif["code"]; libelle: string; unite: "séances" | "h"; defaut: number }[] = [
  { code: "seances_semaine", libelle: "Séances de sport par semaine (au moins)", unite: "séances", defaut: 3 },
  { code: "sommeil_nuit", libelle: "Sommeil par nuit (au moins)", unite: "h", defaut: 7.5 },
  { code: "concentration_jour", libelle: "Concentration par jour (au moins)", unite: "h", defaut: 6 },
  { code: "ecran_jour", libelle: "Temps d'écran par jour (au plus)", unite: "h", defaut: 4 },
];
const enCible = (code: string, saisie: string) => {
  const m = MESURES.find((x) => x.code === code)!;
  const n = Number(saisie.replace(",", "."));
  if (!Number.isFinite(n) || n <= 0) return null;
  return m.unite === "h" ? Math.round(n * 60) : Math.round(n);
};
const heures = (min: number) => `${Math.floor(min / 60)} h ${String(Math.round(min % 60)).padStart(2, "0")}`;
const valeurMesure = (m: MesureObjectif, v: number) => (m.unite === "min" ? heures(v) : `${Math.round(v * 10) / 10} séance${v >= 2 ? "s" : ""}`);

const BADGE: Record<EtatObjectif, { texte: string; couleur: string } | null> = {
  ok: null,
  retard: { texte: "En retard", couleur: "var(--attention)" },
  depasse: { texte: "Dépassé", couleur: "var(--alerte)" },
};

const pct = (x: number) => `${Math.round(x * 100)} %`;
const dateCourte = (iso: string) =>
  new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`));

// Ordre des graphiques en bas de page : sport et école d'abord, puis les autres domaines.
const ORDRE_DOMAINES = ["sport", "ecole"];
const rang = (cle: string) => (ORDRE_DOMAINES.includes(cle) ? ORDRE_DOMAINES.indexOf(cle) : ORDRE_DOMAINES.length);

export type Vue = "semaine" | "mois";

/**
 * Page Objectifs, de haut en bas : l'agenda (semaine de 6 h à 22 h ou mois, au choix, avec le plan
 * du jour ; `jour` : un autre jour que celui-ci), les tâches (trois colonnes sur
 * tablette et ordinateur) avec la note du jour à leur droite sur grand écran, puis les cartes
 * d'objectifs et leurs courbes, sport et école en premier.
 */
export default function ObjectifsVue({ initial, note, vueInitiale, jour }: { initial: ListeObjectifs; note?: EtatNote; vueInitiale: Vue; jour?: string }) {
  const [liste, setListe] = useState(initial);
  const [vue, setVue] = useState(vueInitiale);
  const [versionListe, setVersionListe] = useState(0); // une tâche change dans la note ou le mois
  const [versionAgenda, setVersionAgenda] = useState(0); // une tâche ou le plan change
  const [ouvert, setOuvert] = useState<number | null>(null);
  const dialogue = useRef<HTMLDialogElement>(null);

  const recharger = async () => setListe(await appel<ListeObjectifs>("objectifs"));
  const parDomaine = Object.entries(liste.domaines)
    .map(([cle, libelle]) => ({ cle, libelle, objectifs: liste.objectifs.filter((o) => o.domaine === cle) }))
    .filter((d) => d.objectifs.length > 0)
    .sort((a, b) => rang(a.cle) - rang(b.cle));
  // Fonction (pas un composant) : appelée dans le rendu, elle ne remonte pas les cartes ouvertes.
  const domaine = ({ cle, libelle, objectifs }: { cle: string; libelle: string; objectifs: Objectif[] }, colonnes: string) => (
    <section key={cle} aria-labelledby={`domaine-${cle}`} className="flex min-w-0 flex-col gap-3">
      <h2 id={`domaine-${cle}`} className="text-xs font-bold tracking-widest uppercase texte-doux">
        {libelle}
      </h2>
      <div className={`grid gap-4 ${colonnes}`}>
        {objectifs.map((o) => (
          <CarteObjectif key={o.id} objectif={o} ouvert={ouvert === o.id} basculer={() => setOuvert(ouvert === o.id ? null : o.id)} changement={recharger} />
        ))}
      </div>
    </section>
  );
  const actifs = liste.objectifs.filter((o) => o.statut === "actif").map((o) => ({ id: o.id, titre: o.titre }));

  return (
    <div className="flex min-w-0 flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="texte-doux">
          {liste.objectifs.length === 0
            ? "Aucun objectif pour l'instant."
            : `${liste.objectifs.length} objectif${liste.objectifs.length > 1 ? "s" : ""} en cours.`}
        </p>
        <button type="button" className="bouton bouton-principal flex items-center gap-2" onClick={() => dialogue.current?.showModal()}>
          <Plus aria-hidden size={18} /> Nouvel objectif
        </button>
      </div>

      <section className="verre bloc flex min-w-0 flex-col gap-4 p-4 sm:p-5" aria-label="Agenda">
        <div className="flex flex-wrap items-start gap-x-6 gap-y-4">
          <div className="flex self-start rounded-xl border border-[var(--bord-verre)] p-0.5" role="group" aria-label="Semaine ou mois">
            {(
              [
                ["semaine", "Semaine", CalendarRange],
                ["mois", "Mois", CalendarDays],
              ] as const
            ).map(([cle, libelle, Icone]) => (
              <button
                key={cle}
                type="button"
                aria-pressed={vue === cle}
                onClick={() => setVue(cle)}
                className={`compact flex min-h-9 items-center gap-1.5 rounded-[10px] px-4 text-sm font-semibold pointer-coarse:min-h-11 ${vue === cle ? "bg-[var(--accent)] text-[var(--sur-accent)]" : "texte-doux"}`}
              >
                <Icone aria-hidden size={15} /> {libelle}
              </button>
            ))}
          </div>
          <div className="min-w-0 flex-1 basis-72">
            <PlanDuJour jour={jour} version={versionAgenda} surChangement={() => setVersionAgenda((v) => v + 1)} />
          </div>
        </div>
        {vue === "semaine" ? (
          <SemaineAgenda depart={jour} version={versionAgenda} />
        ) : (
          <TachesJour
            vue="mois"
            depart={jour}
            version={versionAgenda}
            surChangement={() => {
              setVersionListe((v) => v + 1);
              setVersionAgenda((v) => v + 1);
            }}
          />
        )}
      </section>

      <div className={`grid grid-cols-1 gap-5 ${note ? "lg:grid-cols-[minmax(0,1fr)_minmax(20rem,24rem)]" : ""}`}>
        <section className="verre bloc min-w-0 p-4 sm:p-5" aria-labelledby="titre-taches-libres">
          <TachesJour vue="liste" version={versionListe} surChangement={() => setVersionAgenda((v) => v + 1)} />
        </section>
        {/* Note du jour à droite des tâches : seulement sur grand écran (au téléphone, elle a son onglet). */}
        {note && (
          <aside aria-label="Note du jour" className="hidden min-w-0 lg:block">
            <div className="sticky top-4 flex max-h-[calc(100dvh-2rem)] flex-col gap-3 overflow-y-auto pb-4">
              <h2 className="text-xs font-bold tracking-widest uppercase texte-doux">Note du jour</h2>
              <NoteDuJour
                initial={note}
                objectifs={actifs}
                apresAction={() => {
                  setVersionListe((v) => v + 1);
                  setVersionAgenda((v) => v + 1);
                }}
              />
            </div>
          </aside>
        )}
      </div>

      {liste.objectifs.length === 0 && (
        <section className="verre bloc flex flex-col items-start gap-3 p-6" aria-label="Aucun objectif">
          <h2 className="text-xl font-extrabold">Pas encore d&apos;objectif</h2>
          <p className="texte-doux max-w-prose">
            Un objectif, c&apos;est un but avec une date cible (ex. « Passer le PPL », « Finir la boutique NLH »), découpé en
            tâches à cocher. Jarvis suit l&apos;avancement et te prévient si tu prends du retard.
          </p>
          <button type="button" className="bouton bouton-principal flex items-center gap-2" onClick={() => dialogue.current?.showModal()}>
            <Plus aria-hidden size={18} /> Créer mon premier objectif
          </button>
        </section>
      )}

      {/* Sport et École côte à côte sur tablette et ordinateur, puis les autres domaines */}
      <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
        {parDomaine.filter((d) => ORDRE_DOMAINES.includes(d.cle)).map((d) => domaine(d, "grid-cols-1"))}
      </div>
      {parDomaine.filter((d) => !ORDRE_DOMAINES.includes(d.cle)).map((d) => domaine(d, "grid-cols-1 md:grid-cols-2 xl:grid-cols-3"))}

      <NouvelObjectif dialogue={dialogue} domaines={liste.domaines} cree={recharger} />
    </div>
  );
}

function CarteObjectif({ objectif: o, ouvert, basculer, changement }: { objectif: Objectif; ouvert: boolean; basculer: () => void; changement: () => Promise<void> }) {
  const badge = BADGE[o.etat];
  return (
    <article className="verre bloc flex flex-col gap-3 p-4" aria-label={o.titre}>
      <button type="button" onClick={basculer} aria-expanded={ouvert} aria-controls={`taches-${o.id}`} className="flex w-full flex-col gap-2 text-left">
        <span className="flex items-start justify-between gap-3">
          <span className="min-w-0 text-lg font-extrabold leading-tight">{o.titre}</span>
          <ChevronDown aria-hidden size={18} className={`mt-1 shrink-0 transition-transform ${ouvert ? "rotate-180" : ""}`} />
        </span>
        <span className="flex flex-wrap items-center gap-2 text-xs">
          {badge && (
            <span className="rounded-full px-2 font-bold" style={{ color: badge.couleur, border: `1px solid ${badge.couleur}` }}>
              {badge.texte}
            </span>
          )}
          <span className="texte-doux">
            {o.mesure
              ? o.mesure.valeur === null
                ? "Suivi automatique : pas encore de donnée sur 7 jours"
                : `${valeurMesure(o.mesure, o.mesure.valeur)} ${o.mesure.code === "seances_semaine" ? "sur 7 jours" : "en moyenne"} · cible ${o.mesure.sens === "max" ? "≤" : "≥"} ${valeurMesure(o.mesure, o.mesure.cible)}`
              : `${o.nb_faites}/${o.nb_taches} tâche${o.nb_taches > 1 ? "s" : ""}`}
            {o.date_cible ? ` · pour le ${dateCourte(o.date_cible)}` : ""}
          </span>
        </span>
        {o.mesure && <MiniCourbe valeurs={o.mesure.serie.map((p) => p.valeur)} cible={o.mesure.cible} hauteur={56} />}
        <span className="flex items-center gap-3">
          <span
            className="h-1.5 flex-1 overflow-hidden rounded-full bg-[var(--bord-verre)]"
            role="img"
            aria-label={o.mesure ? `Avancement : ${pct(o.avancement)} de la cible` : `Avancement : ${pct(o.avancement)} des tâches faites`}
          >
            <span className="barre block h-full rounded-full bg-[var(--accent)]" style={{ width: pct(o.avancement) }} />
          </span>
          <span className="valeur text-sm font-extrabold tabular-nums">{pct(o.avancement)}</span>
        </span>
      </button>
      {ouvert && <SuiviAuto objectif={o} changement={changement} />}
      {ouvert && <Taches objectifId={o.id} changement={changement} />}
    </article>
  );
}

/** Relier un objectif à une mesure automatique (ou l'en détacher) et régler sa cible. */
function SuiviAuto({ objectif: o, changement }: { objectif: Objectif; changement: () => Promise<void> }) {
  const actuel = MESURES.find((m) => m.code === o.mesure?.code);
  const [code, setCode] = useState<string>(o.mesure?.code ?? "");
  const [cible, setCible] = useState(
    o.mesure ? String(actuel?.unite === "h" ? Math.round((o.mesure.cible / 60) * 10) / 10 : o.mesure.cible).replace(".", ",") : "",
  );
  const [erreur, setErreur] = useState<string | null>(null);
  const choisie = MESURES.find((m) => m.code === code);
  async function enregistrer(e: React.FormEvent) {
    e.preventDefault();
    const valeur = code ? enCible(code, cible || String(choisie!.defaut)) : null;
    if (code && valeur === null) return setErreur("Cible : un nombre positif.");
    try {
      await envoyer(`objectifs/${o.id}`, "PATCH", { mesure: code || null, cible: valeur });
      setErreur(null);
      await changement();
    } catch (err) {
      setErreur(err instanceof ErreurApi ? err.message : "Erreur inattendue.");
    }
  }
  return (
    <form onSubmit={enregistrer} className="flex flex-wrap items-end gap-2 border-t border-[var(--bord-verre)] pt-3 text-sm" aria-label={`Suivi automatique de ${o.titre}`}>
      <label className="flex min-w-48 flex-1 flex-col gap-1 font-semibold">
        Suivi automatique
        <select className="champ" value={code} onChange={(e) => setCode(e.target.value)}>
          <option value="">Aucun (avancement par tâches)</option>
          {MESURES.map((m) => (
            <option key={m.code} value={m.code}>
              {m.libelle}
            </option>
          ))}
        </select>
      </label>
      {choisie && (
        <label className="flex flex-col gap-1 font-semibold">
          Cible ({choisie.unite})
          <input className="champ !w-24 text-right tabular-nums" inputMode="decimal" placeholder={String(choisie.defaut).replace(".", ",")} value={cible} onChange={(e) => setCible(e.target.value)} />
        </label>
      )}
      <button type="submit" className="bouton">
        Enregistrer
      </button>
      {erreur && (
        <p role="alert" className="w-full text-xs" style={{ color: "var(--alerte)" }}>
          {erreur}
        </p>
      )}
    </form>
  );
}

/**
 * Tâches à cocher d'un objectif, ou (`objectifId` null) des tâches rattachées à aucun objectif :
 * celles validées depuis la note du jour et celles ajoutées ici.
 */
function Taches({ objectifId, changement }: { objectifId: number | null; changement: () => Promise<void> }) {
  const chemin = objectifId === null ? "taches" : `objectifs/${objectifId}/taches`;
  const ident = objectifId === null ? "libres" : String(objectifId);
  const [taches, setTaches] = useState<Tache[] | null>(null);
  const [saisie, setSaisie] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);
  const [supprimee, setSupprimee] = useState<Tache | null>(null);
  const minuteur = useRef<ReturnType<typeof setTimeout> | null>(null);

  const charger = async () => setTaches((await appel<{ taches: Tache[] }>(chemin)).taches);
  useEffect(() => {
    void charger().catch((e) => setErreur(e instanceof ErreurApi ? e.message : "Erreur inattendue."));
    return () => {
      if (minuteur.current) clearTimeout(minuteur.current);
    };
  }, [objectifId]);

  async function agir(action: () => Promise<unknown>) {
    setErreur(null);
    try {
      await action();
      await Promise.all([charger(), changement()]);
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : "Erreur inattendue.");
      await charger().catch(() => {});
    }
  }

  function cocher(t: Tache, fait: boolean) {
    setTaches((l) => l?.map((x) => (x.id === t.id ? { ...x, statut: fait ? "fait" : "todo" } : x)) ?? null); // retour immédiat
    void agir(() => envoyer(`taches/${t.id}`, "PATCH", { fait }));
  }

  function supprimer(t: Tache) {
    setTaches((l) => l?.filter((x) => x.id !== t.id) ?? null);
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

  async function ajouter(e: React.FormEvent) {
    e.preventDefault();
    const titre = saisie.trim();
    if (!titre) return;
    setSaisie("");
    await agir(() => envoyer(chemin, "POST", { titre }));
  }

  return (
    <div id={`taches-${ident}`} className={`flex flex-col gap-2 ${objectifId === null ? "" : "border-t border-[var(--bord-verre)] pt-3"}`}>
      {taches === null && !erreur && <p className="texte-doux text-sm">Chargement…</p>}
      {taches && taches.length === 0 && <p className="texte-doux text-sm">Aucune tâche. Ajoute la première ci-dessous.</p>}
      {taches && taches.length > 0 && (
        <ul className="flex flex-col gap-1" aria-label={objectifId === null ? "Tâches hors objectif" : "Tâches"}>
          {taches.map((t) => (
            <li key={t.id} className="group flex items-center gap-3 rounded-xl px-2 py-1.5 hover:bg-[var(--verre)]">
              <CaseRonde id={`tache-${t.id}`} coche={t.statut === "fait"} libelle={t.titre} changer={(f) => cocher(t, f)} />
              <label htmlFor={`tache-${t.id}`} className={`min-w-0 flex-1 text-sm pointer-coarse:flex pointer-coarse:min-h-11 pointer-coarse:flex-wrap pointer-coarse:items-center ${t.statut === "fait" ? "texte-doux line-through" : ""}`}>
                {t.titre}
                {t.date_echeance && <span className="texte-doux ml-2 text-xs">· {dateCourte(t.date_echeance.slice(0, 10))}</span>}
              </label>
              <button type="button" className="texte-doux grid grid-cols-1 place-items-center rounded-lg p-1 hover:text-[var(--alerte)] pointer-coarse:size-11" aria-label={`Supprimer « ${t.titre} »`} onClick={() => supprimer(t)}>
                <Trash2 aria-hidden size={16} />
              </button>
            </li>
          ))}
        </ul>
      )}
      {supprimee && (
        <p role="status" className="flex items-center justify-between gap-2 rounded-xl bg-[var(--verre-fort)] px-3 py-2 text-sm">
          <span className="truncate">« {supprimee.titre} » supprimée.</span>
          <button type="button" className="font-bold text-[var(--accent)] hover:underline pointer-coarse:min-h-11" onClick={annulerSuppression}>
            Annuler
          </button>
        </p>
      )}
      <form onSubmit={ajouter} className="flex gap-2">
        <label htmlFor={`nouvelle-tache-${ident}`} className="sr-only">
          Nouvelle tâche
        </label>
        <input
          id={`nouvelle-tache-${ident}`}
          className="champ compact text-sm"
          placeholder="Nouvelle tâche… (Entrée pour ajouter)"
          value={saisie}
          maxLength={200}
          onChange={(e) => setSaisie(e.target.value)}
        />
        <button type="submit" className="bouton compact shrink-0" aria-label="Ajouter la tâche">
          <Plus aria-hidden size={16} />
        </button>
      </form>
      {erreur && (
        <p role="alert" className="text-sm" style={{ color: "var(--alerte)" }}>
          {erreur}
        </p>
      )}
    </div>
  );
}

function NouvelObjectif({ dialogue, domaines, cree }: { dialogue: React.RefObject<HTMLDialogElement | null>; domaines: Record<string, string>; cree: () => Promise<void> }) {
  const [erreur, setErreur] = useState<string | null>(null);
  const [envoi, setEnvoi] = useState(false);

  async function valider(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const formulaire = e.currentTarget;
    const f = new FormData(formulaire);
    const titre = String(f.get("titre") ?? "").trim();
    if (!titre) {
      setErreur("Donne un titre à l'objectif.");
      return;
    }
    setEnvoi(true);
    setErreur(null);
    try {
      await envoyer("objectifs", "POST", {
        titre,
        domaine: f.get("domaine"),
        date_cible: f.get("date_cible") || null,
        description: f.get("description") || null,
        mesure: f.get("mesure") || null,
        cible: f.get("mesure") && f.get("cible") ? enCible(String(f.get("mesure")), String(f.get("cible"))) : null,
      });
      formulaire.reset();
      dialogue.current?.close();
      await cree();
    } catch (err) {
      setErreur(err instanceof ErreurApi ? err.message : "Erreur inattendue.");
    } finally {
      setEnvoi(false);
    }
  }

  return (
    <dialog ref={dialogue} aria-labelledby="titre-nouvel-objectif" className="palette verre" onClose={() => setErreur(null)}>
      <form onSubmit={valider} className="flex flex-col gap-3 p-5" noValidate>
        <div className="flex items-center justify-between">
          <h2 id="titre-nouvel-objectif" className="text-xl font-extrabold">
            Nouvel objectif
          </h2>
          <button type="button" className="bouton compact !px-2 pointer-coarse:min-w-11" aria-label="Fermer" onClick={() => dialogue.current?.close()}>
            <X aria-hidden size={18} />
          </button>
        </div>
        <label className="flex flex-col gap-1 text-sm font-semibold">
          Titre
          <input name="titre" className="champ" maxLength={200} autoFocus required />
        </label>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <label className="flex flex-col gap-1 text-sm font-semibold">
            Domaine
            <select name="domaine" className="champ" defaultValue="projet-perso">
              {Object.entries(domaines).map(([cle, libelle]) => (
                <option key={cle} value={cle}>
                  {libelle}
                </option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-sm font-semibold">
            Date cible (facultative)
            <input name="date_cible" type="date" className="champ" />
          </label>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-[1fr_7rem]">
          <label className="flex flex-col gap-1 text-sm font-semibold">
            Suivi automatique (facultatif)
            <select name="mesure" className="champ" defaultValue="">
              <option value="">Aucun : avancement par tâches à cocher</option>
              {MESURES.map((m) => (
                <option key={m.code} value={m.code}>
                  {m.libelle}
                </option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-sm font-semibold">
            Cible
            <input name="cible" className="champ text-right tabular-nums" inputMode="decimal" placeholder="ex. 7,5" />
          </label>
        </div>
        <label className="flex flex-col gap-1 text-sm font-semibold">
          Description (facultative)
          <textarea name="description" className="champ min-h-20" maxLength={2000} />
        </label>
        {erreur && (
          <p role="alert" className="text-sm" style={{ color: "var(--alerte)" }}>
            {erreur}
          </p>
        )}
        <div className="flex justify-end gap-2">
          <button type="button" className="bouton" onClick={() => dialogue.current?.close()}>
            Annuler
          </button>
          <button type="submit" className="bouton bouton-principal" disabled={envoi}>
            {envoi ? "Création…" : "Créer l'objectif"}
          </button>
        </div>
      </form>
    </dialog>
  );
}

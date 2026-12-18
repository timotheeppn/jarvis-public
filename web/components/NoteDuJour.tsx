"use client";

import { Check, Pencil, Plus, Sparkles, Undo2, X } from "lucide-react";
import { useState } from "react";

import BoutonDictee from "@/components/BoutonDictee";
import { appareil } from "@/lib/appareil";
import {
  destination,
  LIBELLES_AXE,
  LIBELLES_GENRE,
  LIBELLES_TYPE,
  type EtatNote,
  type Proposition,
  type TypeProposition,
} from "@/lib/cerveau";
import { envoyer, ErreurApi } from "@/lib/client";

const dateCourte = (iso: string) =>
  new Intl.DateTimeFormat("fr-FR", {
    weekday: "short",
    day: "numeric",
    month: "short",
    timeZone: "UTC",
  }).format(new Date(`${iso}T00:00:00Z`));

const duree = (min: number) =>
  min >= 60
    ? `${Math.floor(min / 60)} h${min % 60 ? ` ${String(min % 60).padStart(2, "0")}` : ""}`
    : `${min} min`;


type ObjectifCourt = { id: number; titre: string };

function Etiquettes({
  p,
  objectifs,
}: {
  p: Proposition;
  objectifs: ObjectifCourt[];
}) {
  const objectif = objectifs.find((o) => o.id === p.objectif_id);
  const categorie = p.type === "seance" ? p.details?.categorie : null;
  const items = [
    categorie,
    objectif && `#${objectif.titre}`,
    p.echeance && dateCourte(p.echeance),
    p.heure && (p.heure_fin ? `${p.heure}–${p.heure_fin}` : p.heure),
    p.duree_min && duree(p.duree_min),
    p.priorite && `priorité ${p.priorite}`,
    p.axe && LIBELLES_AXE[p.axe],
    p.projet && `+${p.projet.toUpperCase()}`,
    p.fait && p.type === "tache" && "déjà faite",
    p.origine === "claude" && "trié par Claude",
  ].filter(Boolean) as string[];
  if (!items.length) return null;
  return (
    <ul className="flex flex-wrap gap-1.5 text-xs" aria-label="Détails">
      {items.map((t) => (
        <li
          key={t}
          className="tabular-nums rounded-full border border-[var(--bord-verre)] px-2 py-0.5 texte-doux"
        >
          {t}
        </li>
      ))}
    </ul>
  );
}

function Carte({
  p,
  objectifs,
  categories,
  agir,
}: {
  p: Proposition;
  objectifs: ObjectifCourt[];
  categories: string[];
  agir: (chemin: string, corps?: unknown) => Promise<boolean>;
}) {
  const [type, setType] = useState<TypeProposition>(
    p.type === "inconnu" ? "tache" : p.type,
  );
  const [objectif, setObjectif] = useState<string>(
    p.objectif_id ? String(p.objectif_id) : "",
  );
  const [date, setDate] = useState(p.echeance ?? "");
  // Retouches avant validation : envoyées avec « Valider », seulement si elles changent quelque chose.
  const [edition, setEdition] = useState(false);
  const [titre, setTitre] = useState(p.titre);
  const [dureeMin, setDureeMin] = useState(
    p.duree_min ? String(p.duree_min) : "",
  );
  const [priorite, setPriorite] = useState(
    p.priorite ? String(p.priorite) : "",
  );
  const [axe, setAxe] = useState<string>(p.axe ?? "");
  const [heure, setHeure] = useState(p.heure ?? "");
  const [heureFin, setHeureFin] = useState(p.heure_fin ?? "");
  // Séance : catégorie et exercices ; mesure : valeur (poids, heure, minutes).
  const [categorie, setCategorie] = useState(p.details?.categorie ?? "Autre");
  const [exercices, setExercices] = useState(p.details?.exercices ?? "");
  const [valeur, setValeur] = useState(
    p.details?.valeur != null ? String(p.details.valeur).replace(".", ",") : "",
  );
  const journal = type === "seance" || type === "mesure";
  const traitee = p.statut !== "proposee";
  // Une tâche ordinaire (ni devoir, ni examen, ni to-do de projet) peut être rangée dans un objectif.
  const rangeable =
    type === "tache" && !p.genre && !p.projet && objectifs.length > 0;
  const dateRequise = Boolean(p.genre && !p.echeance);
  const libelle = p.genre ? LIBELLES_GENRE[p.genre] : LIBELLES_TYPE[p.type];

  // « Fermer » abandonne les retouches.
  function fermer() {
    setEdition(false);
    setTitre(p.titre);
    setDate(p.echeance ?? "");
    setDureeMin(p.duree_min ? String(p.duree_min) : "");
    setPriorite(p.priorite ? String(p.priorite) : "");
    setAxe(p.axe ?? "");
    setHeure(p.heure ?? "");
    setHeureFin(p.heure_fin ?? "");
    setCategorie(p.details?.categorie ?? "Autre");
    setExercices(p.details?.exercices ?? "");
    setValeur(
      p.details?.valeur != null
        ? String(p.details.valeur).replace(".", ",")
        : "",
    );
    if (p.type !== "inconnu") setType(p.type);
  }

  function valider() {
    const corps: Record<string, unknown> = {};
    if (type !== p.type) corps.type = type;
    if (rangeable && (objectif ? Number(objectif) : null) !== p.objectif_id)
      corps.objectif_id = objectif ? Number(objectif) : null;
    if (date !== (p.echeance ?? "")) corps.echeance = date || null;
    if (edition) {
      if (titre.trim() !== p.titre) corps.titre = titre;
      if ((dureeMin ? Number(dureeMin) : null) !== p.duree_min)
        corps.duree_min = dureeMin ? Number(dureeMin) : null;
      if ((priorite ? Number(priorite) : null) !== p.priorite)
        corps.priorite = priorite ? Number(priorite) : null;
      if ((axe || null) !== p.axe) corps.axe = axe || null;
      if ((heure || null) !== p.heure) corps.heure = heure || null;
      if ((heureFin || null) !== p.heure_fin)
        corps.heure_fin = heureFin || null;
      if (
        type === "seance" &&
        exercices.trim() !== (p.details?.exercices ?? "")
      )
        corps.exercices = exercices;
      if (
        type === "mesure" &&
        valeur !== String(p.details?.valeur ?? "").replace(".", ",")
      )
        corps.valeur = valeur;
    }
    if (type === "seance" && categorie !== (p.details?.categorie ?? ""))
      corps.categorie = categorie;
    return agir(
      `cerveau/propositions/${p.id}/valider`,
      Object.keys(corps).length ? corps : undefined,
    );
  }
  const choix =
    p.type === "inconnu" ||
    (edition && p.type !== "mesure") ||
    rangeable ||
    (dateRequise && !edition);
  return (
    <li
      className={`verre bloc flex flex-col gap-3 p-4 ${traitee ? "opacity-70" : ""}`}
      aria-label={`${libelle} : ${p.titre}`}
    >
      {/* Étiquette au-dessus : le texte garde toute la largeur de la carte. */}
      <span
        className="self-start rounded-md border border-[var(--bord-verre)] px-2 py-0.5 text-xs font-bold tracking-wide uppercase"
        style={{
          color: p.type === "inconnu" ? "var(--texte-doux)" : "var(--accent)",
        }}
      >
        {libelle}
      </span>
      <p
        className={`font-semibold whitespace-pre-line ${p.statut === "refusee" ? "line-through" : ""}`}
      >
        {p.titre}
      </p>
      {p.type === "seance" && p.details?.exercices && (
        <p className="text-sm texte-doux">{p.details.exercices}</p>
      )}
      <Etiquettes p={p} objectifs={objectifs} />
      {traitee ? (
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <span className="texte-doux" role="note">
            {p.statut === "refusee"
              ? "Refusée"
              : `Validée${p.destination_table ? `, ${destination(p, objectifs)}` : ""}`}
          </span>
          {p.action_id !== null && (
            <button
              type="button"
              className="bouton compact ml-auto flex items-center gap-1.5 text-sm"
              onClick={() => agir(`cerveau/actions/${p.action_id}/annuler`)}
            >
              <Undo2 aria-hidden size={15} /> Annuler
            </button>
          )}
        </div>
      ) : (
        <>
          {edition && (
            <fieldset
              className="flex flex-col gap-2"
              aria-label={`Retouches de « ${p.titre} »`}
            >
              <label className="flex flex-col gap-1 text-xs texte-doux">
                Titre
                <textarea
                  className="champ !min-h-11 resize-y text-base"
                  rows={2}
                  maxLength={500}
                  value={titre}
                  onChange={(e) => setTitre(e.target.value)}
                />
              </label>
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                <label className="flex flex-col gap-1 text-xs texte-doux">
                  {type === "rdv" || journal ? "Jour" : "Échéance"}
                  <input
                    type="date"
                    className="champ text-sm"
                    value={date}
                    onChange={(e) => setDate(e.target.value)}
                  />
                </label>
                {type === "rdv" && (
                  <>
                    <label className="flex flex-col gap-1 text-xs texte-doux">
                      Début
                      <input
                        type="time"
                        className="champ text-sm"
                        value={heure}
                        onChange={(e) => setHeure(e.target.value)}
                      />
                    </label>
                    <label className="flex flex-col gap-1 text-xs texte-doux">
                      Fin
                      <input
                        type="time"
                        className="champ text-sm"
                        value={heureFin}
                        onChange={(e) => setHeureFin(e.target.value)}
                      />
                    </label>
                  </>
                )}
                {type === "mesure" && (
                  <label className="flex flex-col gap-1 text-xs texte-doux">
                    Valeur
                    <input
                      className="champ text-sm"
                      inputMode="decimal"
                      maxLength={20}
                      value={valeur}
                      onChange={(e) => setValeur(e.target.value)}
                    />
                  </label>
                )}
                {type !== "mesure" && (
                  <label className="flex flex-col gap-1 text-xs texte-doux">
                    Durée (min)
                    <input
                      type="number"
                      inputMode="numeric"
                      min={1}
                      max={1440}
                      className="champ text-sm"
                      value={dureeMin}
                      onChange={(e) => setDureeMin(e.target.value)}
                    />
                  </label>
                )}
                {!journal && (
                  <>
                    <label className="flex flex-col gap-1 text-xs texte-doux">
                      Priorité
                      <select
                        className="champ text-sm"
                        value={priorite}
                        onChange={(e) => setPriorite(e.target.value)}
                      >
                        <option value="">Aucune</option>
                        <option value="1">1 (urgent)</option>
                        <option value="2">2</option>
                        <option value="3">3</option>
                        <option value="4">4</option>
                      </select>
                    </label>
                    <label className="flex flex-col gap-1 text-xs texte-doux">
                      Axe
                      <select
                        className="champ text-sm"
                        value={axe}
                        onChange={(e) => setAxe(e.target.value)}
                      >
                        <option value="">Aucun</option>
                        {Object.entries(LIBELLES_AXE).map(([v, l]) => (
                          <option key={v} value={v}>
                            {l}
                          </option>
                        ))}
                      </select>
                    </label>
                  </>
                )}
              </div>
              {type === "seance" && (
                <label className="flex flex-col gap-1 text-xs texte-doux">
                  Exercices
                  <textarea
                    className="champ !min-h-11 resize-y text-base"
                    rows={2}
                    maxLength={1000}
                    value={exercices}
                    onChange={(e) => setExercices(e.target.value)}
                  />
                </label>
              )}
            </fieldset>
          )}
          {choix && (
            <div className="flex flex-wrap gap-2">
              {(p.type === "inconnu" || edition) && p.type !== "seance" && (
                <select
                  className="champ min-w-36 flex-1 text-sm"
                  aria-label={`Type de « ${p.titre} »`}
                  value={type}
                  onChange={(e) => setType(e.target.value as TypeProposition)}
                >
                  {(
                    [
                      "tache",
                      "rdv",
                      "seance",
                      "decision",
                      "idee",
                      "appris",
                    ] as const
                  ).map((t) => (
                    <option key={t} value={t}>
                      {LIBELLES_TYPE[t]}
                    </option>
                  ))}
                </select>
              )}
              {type === "seance" && (
                <select
                  className="champ min-w-36 flex-1 text-sm"
                  aria-label={`Catégorie de « ${p.titre} »`}
                  value={categorie}
                  onChange={(e) => setCategorie(e.target.value)}
                >
                  {categories.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              )}
              {rangeable && (
                <select
                  className="champ min-w-36 flex-1 text-sm"
                  aria-label={`Objectif de « ${p.titre} »`}
                  value={objectif}
                  onChange={(e) => setObjectif(e.target.value)}
                >
                  <option value="">Sans objectif</option>
                  {objectifs.map((o) => (
                    <option key={o.id} value={o.id}>
                      {o.titre}
                    </option>
                  ))}
                </select>
              )}
              {dateRequise && !edition && (
                <input
                  type="date"
                  className="champ min-w-36 flex-1 text-sm"
                  aria-label={`Date de « ${p.titre} »`}
                  value={date}
                  onChange={(e) => setDate(e.target.value)}
                />
              )}
            </div>
          )}
          <div className="grid grid-cols-3 gap-2">
            <button
              type="button"
              className="bouton bouton-principal flex items-center justify-center gap-1.5 !px-2"
              onClick={() => valider()}
            >
              <Check aria-hidden size={17} /> Valider
            </button>
            <button
              type="button"
              className="bouton flex items-center justify-center gap-1.5 !px-2"
              aria-expanded={edition}
              onClick={() => (edition ? fermer() : setEdition(true))}
            >
              <Pencil aria-hidden size={16} /> {edition ? "Fermer" : "Modifier"}
            </button>
            <button
              type="button"
              className="bouton flex items-center justify-center gap-1.5 !px-2"
              onClick={() => agir(`cerveau/propositions/${p.id}/refuser`)}
            >
              <X aria-hidden size={17} /> Refuser
            </button>
          </div>
        </>
      )}
    </li>
  );
}

/** `apresAction` : appelé après chaque validation, refus ou annulation (la page Objectifs recharge ses tâches). */
export default function NoteDuJour({
  initial,
  objectifs = [],
  apresAction,
}: {
  initial: EtatNote;
  objectifs?: ObjectifCourt[];
  apresAction?: () => void;
}) {
  const [etat, setEtat] = useState(initial);
  const [texte, setTexte] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [envoi, setEnvoi] = useState(false);

  const agir = async (chemin: string, corps?: unknown) => {
    setErreur(null);
    setInfo(null);
    try {
      setEtat(await envoyer<EtatNote>(chemin, "POST", corps));
      apresAction?.();
      return true;
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : "Erreur inattendue.");
      return false;
    }
  };

  async function ajouter(e: React.SyntheticEvent) {
    e.preventDefault();
    if (!texte.trim()) return setErreur("Écris quelque chose avant d'ajouter.");
    setEnvoi(true);
    const avant = etat.propositions.filter(
      (p) => p.statut === "proposee",
    ).length;
    try {
      setErreur(null);
      const suivant = await envoyer<EtatNote>("cerveau/notes", "POST", {
        texte,
        source: appareil(),
        date: etat.date,
      });
      setEtat(suivant);
      setTexte("");
      const n =
        suivant.propositions.filter((p) => p.statut === "proposee").length -
        avant;
      const echec =
        suivant.tri === "echec"
          ? " Claude n'a pas répondu : qualifie à la main ou redemande-lui."
          : "";
      setInfo(
        (n > 0
          ? `Ajouté. ${n} proposition${n > 1 ? "s" : ""} à valider.`
          : "Ajouté à la note.") + echec,
      );
    } catch (err) {
      setErreur(err instanceof ErreurApi ? err.message : "Erreur inattendue.");
    } finally {
      setEnvoi(false);
    }
  }

  async function demanderAClaude() {
    setEnvoi(true);
    setErreur(null);
    setInfo(null);
    try {
      const suivant = await envoyer<EtatNote>(
        `cerveau/notes/${etat.date}/trier`,
        "POST",
      );
      setEtat(suivant);
      setInfo(
        suivant.tri === "fait"
          ? "Claude a trié la note."
          : suivant.tri === "echec"
            ? "Claude n'a pas répondu, réessaie plus tard."
            : "Rien de plus à trier.",
      );
    } catch (err) {
      setErreur(err instanceof ErreurApi ? err.message : "Erreur inattendue.");
    } finally {
      setEnvoi(false);
    }
  }

  const aValider = etat.propositions.filter((p) => p.statut === "proposee");
  const aQualifier = aValider.some((p) => p.type === "inconnu");
  const traitees = etat.propositions.filter((p) => p.statut !== "proposee");

  return (
    <div className="flex flex-col gap-5">
      <form
        onSubmit={ajouter}
        className="verre bloc flex flex-col gap-3 p-4 sm:p-5"
        aria-label="Ajouter à la note du jour"
      >
        <label htmlFor="note-du-jour" className="text-sm font-semibold">
          Note du jour
        </label>
        <textarea
          id="note-du-jour"
          className="champ !min-h-48 resize-y text-base leading-relaxed"
          placeholder={
            "Écris en vrac. Par exemple :\nce matin street workout 45 min, 4x10 pompes\npesée 72,4, levé à 7h\nappeler le garage avant vendredi\n- [ ] TD 3 @etudes ~2h"
          }
          value={texte}
          maxLength={20000}
          onChange={(e) => setTexte(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) ajouter(e);
          }}
        />
        <div className="flex gap-2">
          <button
            type="submit"
            className="bouton bouton-principal flex flex-1 items-center justify-center gap-2"
            disabled={envoi}
          >
            <Plus aria-hidden size={18} />{" "}
            {envoi ? (etat.ia ? "Claude trie ta note…" : "Ajout…") : "Ajouter"}
          </button>
          {/* Dictée : le PC ajoute le texte directement à la note (rien ne se perd si l'app se
              ferme pendant la transcription) ; le brouillon en cours n'est pas touché. */}
          <BoutonDictee
            note={{
              date: etat.date,
              onEtat: (suivant) => {
                setErreur(null);
                setEtat(suivant);
                setInfo(
                  suivant.tri === "echec"
                    ? "Dictée ajoutée à la note. Claude n'a pas répondu : qualifie à la main ou redemande-lui."
                    : "Dictée ajoutée à la note.",
                );
              },
            }}
            onErreur={setErreur}
          />
        </div>
        <p className="texte-doux text-xs">
          Le texte est gardé tel quel. Jarvis le découpe
          {etat.ia ? ", Claude trie le texte libre" : ""} et propose tâches,
          séances, mesures, décisions et idées : rien n&apos;est enregistré
          ailleurs sans ta validation.
        </p>
      </form>

      {erreur && (
        <p role="alert" className="text-sm" style={{ color: "var(--alerte)" }}>
          {erreur}
        </p>
      )}
      <p role="status" className="text-sm texte-doux empty:hidden">
        {info}
      </p>

      <section
        aria-labelledby="titre-a-valider"
        className="flex flex-col gap-3"
      >
        <div className="flex flex-wrap items-center gap-2">
          <h2
            id="titre-a-valider"
            className="text-xs font-bold tracking-widest uppercase texte-doux"
          >
            À valider ({aValider.length})
          </h2>
          {etat.ia && aQualifier && (
            <button
              type="button"
              className="bouton compact ml-auto flex items-center gap-1.5 text-sm"
              disabled={envoi}
              onClick={demanderAClaude}
            >
              <Sparkles aria-hidden size={15} /> Demander à Claude
            </button>
          )}
        </div>
        {aValider.length === 0 ? (
          <p className="texte-doux text-sm">
            Rien à valider pour l&apos;instant.
          </p>
        ) : (
          <ul
            className="flex flex-col gap-3"
            aria-label="Propositions à valider"
          >
            {aValider.map((p) => (
              <Carte
                key={p.id}
                p={p}
                objectifs={objectifs}
                categories={etat.categories_sport ?? []}
                agir={agir}
              />
            ))}
          </ul>
        )}
      </section>

      {traitees.length > 0 && (
        <section
          aria-labelledby="titre-traitees"
          className="flex flex-col gap-3"
        >
          <h2
            id="titre-traitees"
            className="text-xs font-bold tracking-widest uppercase texte-doux"
          >
            Traitées aujourd&apos;hui
          </h2>
          <ul
            className="flex flex-col gap-3"
            aria-label="Propositions traitées"
          >
            {traitees.map((p) => (
              <Carte
                key={p.id}
                p={p}
                objectifs={objectifs}
                categories={etat.categories_sport ?? []}
                agir={agir}
              />
            ))}
          </ul>
        </section>
      )}

      {etat.texte && (
        <details className="verre bloc p-4 text-sm">
          <summary className="cursor-pointer font-semibold">
            Texte du jour ({etat.morceaux.length} ajout
            {etat.morceaux.length > 1 ? "s" : ""})
          </summary>
          <pre className="mt-3 font-sans whitespace-pre-wrap texte-doux">
            {etat.texte}
          </pre>
        </details>
      )}
    </div>
  );
}

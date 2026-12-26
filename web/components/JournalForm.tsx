"use client";

import { CheckCircle2, Plus, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";

import type { Journal, Seance } from "@/lib/types";

type Props = { date: string; journal: Journal | null; categories: string[] };

// Coche verte « déjà enregistré ».
function Valide({ libelle }: { libelle?: string }) {
  const a11y = libelle ? { role: "img", "aria-label": libelle } : { "aria-hidden": true };
  return <CheckCircle2 {...a11y} size={18} className="shrink-0" style={{ color: "var(--ok)" }} />;
}

// En-tête d'un petit bloc : titre, et la coche verte si c'est déjà enregistré.
function Titre({ children, rempli = false }: { children: React.ReactNode; rempli?: boolean }) {
  return (
    <legend className="mb-3 flex items-center gap-2 font-extrabold">
      {children}
      {rempli && <Valide libelle="déjà rempli" />}
    </legend>
  );
}

const vide = (v: string | number | null | undefined) => (v === null || v === undefined ? "" : String(v));
const duree = (min: number) => (min >= 60 ? `${Math.floor(min / 60)} h ${String(min % 60).padStart(2, "0")}` : `${min} min`);
const court = (texte: string, n = 90) => (texte.length > n ? `${texte.slice(0, n - 1).trimEnd()}…` : texte);

/** Ce qui est déjà enregistré ce jour-là (valeurs en base, pas la saisie en cours), une ligne par
 * élément avec un aperçu : on voit d'un coup d'œil ce qu'il reste à remplir. */
function apercu(j: Journal | null): { cle: string; libelle: string; texte: string }[] {
  if (!j) return [];
  const l: { cle: string; libelle: string; texte: string }[] = [];
  if (j.travail_redige) l.push({ cle: "travail", libelle: "Travail", texte: court(j.travail_redige) });
  if (j.notions) l.push({ cle: "notions", libelle: "Notions", texte: court(j.notions) });
  if (j.seances.length) l.push({ cle: "sport", libelle: "Sport", texte: j.seances.map((s) => `${s.categorie}${s.duree_min ? ` ${s.duree_min} min` : ""}`).join(", ") });
  else if (j.sans_sport) l.push({ cle: "sport", libelle: "Sport", texte: "pas de sport (repos)" });
  if (j.focus_min !== null) l.push({ cle: "focus", libelle: "Concentration", texte: duree(j.focus_min) });
  if (j.ecran_min !== null && j.ecran_min !== undefined) l.push({ cle: "ecran", libelle: "Écran", texte: duree(j.ecran_min) });
  const nuit = [j.lever && `lever ${j.lever}`, j.coucher && `coucher ${j.coucher}`, j.sommeil_min !== null && `${duree(j.sommeil_min)} de sommeil`].filter(Boolean);
  if (nuit.length) l.push({ cle: "sommeil", libelle: "Sommeil", texte: nuit.join(" · ") });
  if (j.poids_kg !== null) l.push({ cle: "poids", libelle: "Poids", texte: `${j.poids_kg} kg` });
  return l;
}

/**
 * Formulaire du journal d'un jour, découpé en petites cartes.
 * Les champs sont gardés en texte (ce que l'utilisateur tape) et convertis à l'envoi : un nombre
 * illisible bloque l'envoi au lieu de partir vide, ce qui effacerait la valeur déjà enregistrée
 * (l'API fusionne : un champ envoyé à null est effacé).
 * Seuls les champs changés ici partent : la page restée ouverte sur le PC n'efface pas ce que
 * l'iPhone (ou le chrono) a écrit entre-temps.
 */
export default function JournalForm({ date, journal, categories }: Props) {
  const router = useRouter();
  const [valeurs, setValeurs] = useState({
    travail_redige: vide(journal?.travail_redige),
    notions: vide(journal?.notions),
    focus_min: vide(journal?.focus_min),
    coucher: vide(journal?.coucher),
    lever: vide(journal?.lever),
    ecran_min: vide(journal?.ecran_min),
  });
  const [seances, setSeances] = useState<Seance[]>(journal?.seances ?? []);
  const [sansSport, setSansSport] = useState(Boolean(journal?.sans_sport));
  const deja = apercu(journal);
  const [etat, setEtat] = useState<{ type: "ok" | "erreur"; texte: string } | null>(null);
  const [envoi, setEnvoi] = useState(false);
  const envoye = useRef({ ...valeurs, seances, sansSport }); // dernier état connu du serveur

  const maj = (cle: keyof typeof valeurs) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
    setValeurs((v) => ({ ...v, [cle]: e.target.value }));

  async function enregistrer(e: React.FormEvent) {
    e.preventDefault();
    // Un nombre illisible bloque l'envoi : sinon il partirait vide et effacerait la valeur déjà enregistrée.
    const invalides: string[] = [];
    const nombre = (s: string, nom: string) => {
      if (s.trim() === "") return null;
      const n = Number(s.trim().replace(",", "."));
      if (Number.isNaN(n)) invalides.push(nom);
      return n;
    };
    const avant = envoye.current;
    const complet = {
      ...valeurs,
      focus_min: nombre(valeurs.focus_min, "Concentration"),
      ecran_min: nombre(valeurs.ecran_min, "Temps d'écran"),
      seances: seances.filter((s) => s.categorie),
      sans_sport: sansSport && seances.length === 0,
    };
    const sport = JSON.stringify([seances, sansSport]) !== JSON.stringify([avant.seances, avant.sansSport]);
    const corps = Object.fromEntries(
      Object.entries(complet).filter(([cle]) =>
        cle === "seances" || cle === "sans_sport" ? sport : valeurs[cle as keyof typeof valeurs] !== avant[cle as keyof typeof valeurs],
      ),
    );
    if (invalides.length) {
      setEtat({ type: "erreur", texte: `${invalides.join(", ")} : nombre attendu (ex. 45). Rien n'a été enregistré.` });
      return;
    }
    setEnvoi(true);
    setEtat(null);
    try {
      const r = await fetch(`/api/jarvis/journal/${date}`, { method: "PUT", body: JSON.stringify(corps) });
      if (r.ok) {
        envoye.current = { ...valeurs, seances, sansSport };
        setEtat({ type: "ok", texte: "Journée enregistrée." });
        router.refresh();
      } else {
        const detail = ((await r.json()) as { detail?: unknown }).detail;
        setEtat({ type: "erreur", texte: typeof detail === "string" ? detail : "Une valeur n'est pas valide. Vérifie les nombres et les heures." });
      }
    } catch {
      setEtat({ type: "erreur", texte: "L'API ne répond pas. Rien n'a été enregistré." });
    } finally {
      setEnvoi(false);
    }
  }

  return (
    <form onSubmit={enregistrer} className="grid grid-cols-2 gap-4 lg:grid-cols-4" aria-label="Journal du jour" autoComplete="off">
      {deja.length > 0 && (
        <section className="verre bloc col-span-full flex flex-col gap-2 p-4" aria-labelledby="titre-deja">
          <h2 id="titre-deja" className="flex items-center gap-2 font-extrabold">
            <Valide /> Déjà rempli
          </h2>
          <ul className="grid gap-x-6 gap-y-1 text-sm sm:grid-cols-2">
            {deja.map((d) => (
              <li key={d.cle} className="flex min-w-0 items-baseline gap-2">
                <CheckCircle2 aria-hidden size={14} className="shrink-0 self-center" style={{ color: "var(--ok)" }} />
                <span className="shrink-0 font-semibold">{d.libelle}</span>
                <span className="texte-doux min-w-0 truncate" title={d.texte}>
                  {d.texte}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}
      <fieldset className="verre bloc col-span-2 flex flex-col p-4">
        <Titre rempli={Boolean(journal?.travail_redige)}>Travail</Titre>
        <label className="flex flex-1 flex-col gap-1 text-sm font-semibold">
          <span className="texte-doux">Ce que j&apos;ai rédigé</span>
          <textarea className="champ min-h-24 flex-1" value={valeurs.travail_redige} onChange={maj("travail_redige")} />
        </label>
      </fieldset>

      <fieldset className="verre bloc col-span-2 flex flex-col p-4">
        <Titre rempli={Boolean(journal?.notions)}>Apprentissage</Titre>
        <label className="flex flex-1 flex-col gap-1 text-sm font-semibold">
          <span className="texte-doux">Notions apprises</span>
          <textarea className="champ min-h-24 flex-1" value={valeurs.notions} onChange={maj("notions")} />
        </label>
      </fieldset>

      {/* NLH n'est pas un champ du jour : son avancée se note dans Projet perso (mêmes colonnes,
          que l'API garde puisqu'elles ne sont plus envoyées d'ici). */}
      <fieldset className="verre bloc col-span-2 flex flex-col gap-2 p-4">
        <Titre rempli={Boolean(journal?.seances.length || journal?.sans_sport)}>
          Sport et kiné
        </Titre>
        {seances.length === 0 && (
          <label className="flex w-fit items-center gap-2 text-sm font-semibold pointer-coarse:min-h-11">
            <input type="checkbox" className="size-4" checked={sansSport} onChange={(e) => setSansSport(e.target.checked)} />
            Pas de sport aujourd&apos;hui (repos)
          </label>
        )}
        {seances.map((s, i) => (
          <div key={i} className="grid grid-cols-[1fr_5rem_auto] gap-2 xl:grid-cols-[10rem_5rem_1fr_auto]">
            <select
              aria-label={`Catégorie de la séance ${i + 1}`}
              className="champ"
              value={s.categorie}
              onChange={(e) => setSeances((l) => l.map((x, j) => (j === i ? { ...x, categorie: e.target.value } : x)))}
            >
              {categories.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
            <input
              aria-label={`Durée en minutes de la séance ${i + 1}`}
              className="champ"
              inputMode="numeric"
              placeholder="45…"
              value={vide(s.duree_min)}
              onChange={(e) =>
                setSeances((l) => l.map((x, j) => (j === i ? { ...x, duree_min: e.target.value.replace(/\D/g, "") ? Number(e.target.value.replace(/\D/g, "")) : null } : x)))
              }
            />
            <input
              aria-label={`Détail de la séance ${i + 1}`}
              className="champ col-span-2 xl:col-span-1"
              placeholder="Détail…"
              value={vide(s.notes)}
              onChange={(e) => setSeances((l) => l.map((x, j) => (j === i ? { ...x, notes: e.target.value } : x)))}
            />
            <button
              type="button"
              className="bouton row-start-1 col-start-3 xl:row-auto xl:col-auto"
              aria-label={`Supprimer la séance ${i + 1}`}
              onClick={() => setSeances((l) => l.filter((_, j) => j !== i))}
            >
              <Trash2 aria-hidden size={18} />
            </button>
          </div>
        ))}
        <button
          type="button"
          className="bouton flex w-fit items-center gap-2"
          onClick={() => {
            setSansSport(false);
            setSeances((l) => [...l, { categorie: categories[0] ?? "Autre", duree_min: null, notes: null }]);
          }}
        >
          <Plus aria-hidden size={18} /> Ajouter une séance
        </button>
      </fieldset>

      <fieldset className="verre bloc p-4">
        <Titre rempli={journal?.focus_min !== null && journal?.focus_min !== undefined}>Concentration</Titre>
        <label className="flex flex-col gap-1 text-sm font-semibold">
          Concentration (min)
          <input className="champ" inputMode="numeric" value={valeurs.focus_min} onChange={maj("focus_min")} />
        </label>
      </fieldset>


      <fieldset className="verre bloc p-4">
        <Titre rempli={journal?.ecran_min !== null && journal?.ecran_min !== undefined}>Écran</Titre>
        <label className="flex flex-col gap-1 text-sm font-semibold">
          Temps d&apos;écran (min)
          <input className="champ" inputMode="numeric" placeholder="240" value={valeurs.ecran_min} onChange={maj("ecran_min")} />
        </label>
      </fieldset>

      <fieldset className="verre bloc col-span-2 grid grid-cols-2 gap-3 p-4">
        <Titre rempli={Boolean(journal?.lever && journal?.coucher)}>Sommeil</Titre>
        {/* Dans l'ordre de la journée : lever ce matin, coucher ce soir. Le sommeil d'une nuit est
            compté le jour du réveil (coucher de la veille → lever du jour). */}
        <label className="flex flex-col gap-1 text-sm font-semibold">
          Lever (ce matin)
          <input className="champ" placeholder="07:15" value={valeurs.lever} onChange={maj("lever")} />
        </label>
        <label className="flex flex-col gap-1 text-sm font-semibold">
          Coucher (ce soir)
          <input className="champ" placeholder="23:30" value={valeurs.coucher} onChange={maj("coucher")} />
        </label>
      </fieldset>

      <div className="col-span-full flex flex-wrap items-center gap-3 pt-1">
        <button type="submit" className="bouton bouton-principal" disabled={envoi}>
          {envoi ? "Enregistrement…" : "Enregistrer ma journée"}
        </button>
        {etat && (
          <p role={etat.type === "erreur" ? "alert" : "status"} style={{ color: etat.type === "erreur" ? "var(--alerte)" : "var(--accent)" }}>
            {etat.texte}
          </p>
        )}
      </div>
    </form>
  );
}

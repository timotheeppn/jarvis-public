"use client";

import { ArrowRight, ExternalLink, Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import PilotestSuivi from "@/components/PilotestSuivi";
import { envoyer, ErreurApi } from "@/lib/client";
import type { EtapePilote, ProgrammePilote, TableauPilote } from "@/lib/types";

type Agir = (chemin: string, methode: string, corps?: unknown) => Promise<boolean>;

const dateCourte = (iso: string) =>
  new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`));

// Ordre du parcours de candidature : le bouton « en un clic » propose l'étape suivante.
const SUIVANT: Record<string, string> = {
  "À surveiller": "Candidature ouverte",
  "Candidature ouverte": "En préparation",
  "En préparation": "Candidature envoyée",
  "Candidature envoyée": "Sélections en cours",
  "Sélections en cours": "Accepté",
};

function Etapes({ etapes, agir, nom, programmeId }: { etapes: EtapePilote[]; agir: Agir; nom: string; programmeId: number | null }) {
  const [titre, setTitre] = useState("");
  const [echeance, setEcheance] = useState("");
  return (
    <div className="flex flex-col gap-1">
      {etapes.length > 0 && (
        <ul className="flex flex-col" aria-label={`Étapes ${nom}`}>
          {etapes.map((e) => (
            <li key={e.id} className="flex items-center gap-2 rounded-lg px-1 py-1 text-sm hover:bg-[var(--verre)]">
              <input type="checkbox" id={`et-${e.id}`} className="h-4 w-4 accent-[var(--accent)]" checked={Boolean(e.fait)} onChange={(ev) => agir(`pilote/etapes/${e.id}`, "PATCH", { fait: ev.target.checked })} />
              <label htmlFor={`et-${e.id}`} className={`min-w-0 flex-1 ${e.fait ? "texte-doux line-through" : ""}`}>
                {e.titre}
                {e.echeance && <span className="texte-doux ml-2 text-xs">· {dateCourte(e.echeance)}</span>}
              </label>
              <button type="button" className="texte-doux grid grid-cols-1 place-items-center rounded p-0.5 hover:text-[var(--alerte)] pointer-coarse:size-11" aria-label={`Supprimer l'étape ${e.titre}`} onClick={() => agir(`pilote/etapes/${e.id}`, "DELETE")}>
                <Trash2 aria-hidden size={14} />
              </button>
            </li>
          ))}
        </ul>
      )}
      <form
        className="flex gap-2"
        onSubmit={async (e) => {
          e.preventDefault();
          if (titre.trim() && (await agir("pilote/etapes", "POST", { titre: titre.trim(), programme_id: programmeId, echeance: echeance || null }))) {
            setTitre("");
            setEcheance("");
          }
        }}
      >
        <input className="champ compact text-sm" aria-label={`Nouvelle étape ${nom}`} placeholder="Nouvelle étape… (Entrée)" value={titre} onChange={(e) => setTitre(e.target.value)} />
        <input type="date" className="champ compact !w-auto text-sm" aria-label={`Échéance de la nouvelle étape ${nom}`} value={echeance} onChange={(e) => setEcheance(e.target.value)} />
      </form>
    </div>
  );
}

function CarteProgramme({ p, statuts, agir }: { p: ProgrammePilote; statuts: string[]; agir: Agir }) {
  const suivant = SUIVANT[p.statut];
  const j = p.jours_restants;
  return (
    <article className="verre bloc flex flex-col gap-3 p-4" aria-label={p.nom}>
      <header className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 className="font-extrabold leading-tight">
            {p.url ? (
              <a href={p.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 hover:text-[var(--accent)] pointer-coarse:min-h-11">
                {p.nom} <ExternalLink aria-hidden size={13} />
                <span className="sr-only">(nouvel onglet)</span>
              </a>
            ) : (
              p.nom
            )}
          </h3>
          <p className="texte-doux text-xs">{[p.organisme, p.pays, p.langue].filter(Boolean).join(" · ") || "—"}</p>
        </div>
        {p.proche && j !== null && (
          <span className="shrink-0 rounded-full px-2 text-xs font-bold" style={{ color: "var(--alerte)", border: "1px solid var(--alerte)" }}>
            {j === 0 ? "Clôture aujourd'hui" : `Clôture dans ${j} j`}
          </span>
        )}
      </header>
      <dl className="grid grid-cols-2 gap-x-3 gap-y-1 text-xs">
        <dt className="texte-doux">Date limite</dt>
        <dd className="tabular-nums">{p.date_limite ? dateCourte(p.date_limite) : "—"}</dd>
        <dt className="texte-doux">Financement</dt>
        <dd className="truncate pointer-coarse:line-clamp-2 pointer-coarse:whitespace-normal" title={p.financement ?? ""}>
          {p.financement ?? "—"}
        </dd>
      </dl>
      <div className="flex flex-wrap items-center gap-2">
        <select className="champ compact !w-auto text-sm" aria-label={`Statut de ${p.nom}`} value={p.statut} onChange={(e) => agir(`pilote/programmes/${p.id}`, "PATCH", { statut: e.target.value })}>
          {statuts.map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
        {suivant && (
          <button type="button" className="bouton compact !px-3 flex items-center gap-1 text-sm" onClick={() => agir(`pilote/programmes/${p.id}`, "PATCH", { statut: suivant })}>
            <ArrowRight aria-hidden size={14} /> {suivant}
          </button>
        )}
      </div>
      <details className="text-sm">
        <summary className="texte-doux cursor-pointer text-xs font-semibold">
          Étapes ({p.nb_faites}/{p.nb_etapes}){p.conditions ? " · conditions" : ""}
        </summary>
        <div className="mt-2 flex flex-col gap-2">
          {p.conditions && <p className="texte-doux text-xs whitespace-pre-line">{p.conditions}</p>}
          <Etapes etapes={p.etapes} agir={agir} nom={p.nom} programmeId={p.id} />
        </div>
      </details>
    </article>
  );
}

export default function PiloteVue({ initial }: { initial: TableauPilote }) {
  const [t, setT] = useState(initial);
  const [erreur, setErreur] = useState<string | null>(null);
  const [voirClos, setVoirClos] = useState(false);
  const [nouveau, setNouveau] = useState({ nom: "", pays: "", date_limite: "", url: "", financement: "" });
  const [lien, setLien] = useState({ titre: "", url: "", categorie: initial.categories_liens[0] });

  const agir: Agir = async (chemin, methode, corps) => {
    setErreur(null);
    try {
      setT(await envoyer<TableauPilote>(chemin, methode, corps));
      return true;
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : "Erreur inattendue.");
      return false;
    }
  };

  const clos = (p: ProgrammePilote) => t.statuts_clos.includes(p.statut);
  const visibles = t.programmes.filter((p) => voirClos || !clos(p));
  const proches = t.programmes.filter((p) => p.proche);

  return (
    <div className="flex flex-col gap-5">
      {erreur && (
        <p role="alert" className="text-sm" style={{ color: "var(--alerte)" }}>
          {erreur}
        </p>
      )}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <p className="verre bloc flex flex-col p-4">
          <span className="valeur text-3xl font-extrabold tabular-nums">{t.resume.actifs}</span>
          <span className="texte-doux text-xs">candidature{t.resume.actifs > 1 ? "s" : ""} en cours sur {t.resume.programmes} programmes</span>
        </p>
        <p className="verre bloc flex flex-col p-4">
          <span className="valeur text-3xl font-extrabold tabular-nums">
            {t.resume.parcours_fait}/{t.resume.parcours_total}
          </span>
          <span className="texte-doux text-xs">étapes du parcours faites</span>
        </p>
        <p className="verre bloc flex flex-col p-4" style={proches.length ? { borderColor: "var(--alerte)" } : undefined}>
          <span className="text-3xl font-extrabold tabular-nums" style={proches.length ? { color: "var(--alerte)" } : undefined}>
            {proches.length}
          </span>
          <span className="texte-doux text-xs">date{proches.length > 1 ? "s" : ""} limite{proches.length > 1 ? "s" : ""} dans moins de {t.proche_j} jours</span>
        </p>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1.618fr)_minmax(0,1fr)]">
        <section aria-labelledby="titre-programmes" className="flex flex-col gap-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 id="titre-programmes" className="text-xs font-bold tracking-widest uppercase texte-doux">
              Programmes cadets
            </h2>
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" className="h-4 w-4 accent-[var(--accent)]" checked={voirClos} onChange={(e) => setVoirClos(e.target.checked)} />
              Afficher les programmes refusés ou fermés
            </label>
          </div>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {visibles.map((p) => (
              <CarteProgramme key={p.id} p={p} statuts={t.statuts} agir={agir} />
            ))}
          </div>
          <details className="verre bloc p-4">
            <summary className="cursor-pointer text-sm font-bold">Ajouter un programme</summary>
            <form
              className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2"
              aria-label="Ajouter un programme"
              onSubmit={async (e) => {
                e.preventDefault();
                if (!nouveau.nom.trim()) return setErreur("Le nom du programme est obligatoire.");
                const corps = Object.fromEntries(Object.entries(nouveau).filter(([, v]) => v.trim() !== ""));
                if (await agir("pilote/programmes", "POST", corps)) setNouveau({ nom: "", pays: "", date_limite: "", url: "", financement: "" });
              }}
            >
              {(
                [
                  ["nom", "Nom"],
                  ["pays", "Pays"],
                  ["date_limite", "Date limite"],
                  ["url", "Site (https://…)"],
                  ["financement", "Financement"],
                ] as const
              ).map(([cle, libelle]) => (
                <label key={cle} className="flex flex-col gap-1 text-sm font-semibold">
                  {libelle}
                  <input className="champ" type={cle === "date_limite" ? "date" : "text"} value={nouveau[cle]} onChange={(e) => setNouveau({ ...nouveau, [cle]: e.target.value })} />
                </label>
              ))}
              <button type="submit" className="bouton bouton-principal flex items-center justify-center gap-2 self-end">
                <Plus aria-hidden size={16} /> Ajouter
              </button>
            </form>
          </details>
        </section>

        <div className="flex flex-col gap-5">
          <PilotestSuivi />
          <section aria-labelledby="titre-parcours" className="verre bloc flex flex-col gap-3 p-4">
            <h2 id="titre-parcours" className="text-xs font-bold tracking-widest uppercase texte-doux">
              Mon parcours (médical, anglais, tests…)
            </h2>
            <Etapes etapes={t.parcours} agir={agir} nom="du parcours" programmeId={null} />
          </section>

          <section aria-labelledby="titre-liens" className="verre bloc flex flex-col gap-3 p-4">
            <h2 id="titre-liens" className="text-xs font-bold tracking-widest uppercase texte-doux">
              Liens utiles
            </h2>
            {t.categories_liens.map((cat) => {
              const liste = t.liens.filter((l) => l.categorie === cat);
              return liste.length ? (
                <div key={cat} className="flex flex-col gap-1">
                  <h3 className="texte-doux text-xs font-semibold">{cat}</h3>
                  <ul className="flex flex-col gap-1" aria-label={`Liens ${cat}`}>
                    {liste.map((l) => (
                      <li key={l.id} className="flex items-center gap-2 text-sm">
                        {l.url ? (
                          <a href={l.url} target="_blank" rel="noopener noreferrer" className="inline-flex min-w-0 flex-1 items-center gap-1 hover:text-[var(--accent)] pointer-coarse:min-h-11">
                            <span className="truncate">{l.titre}</span> <ExternalLink aria-hidden size={13} className="shrink-0" />
                            <span className="sr-only">(nouvel onglet)</span>
                          </a>
                        ) : (
                          <span className="min-w-0 flex-1 truncate">{l.titre}</span>
                        )}
                        <button type="button" className="texte-doux grid grid-cols-1 place-items-center rounded p-0.5 hover:text-[var(--alerte)] pointer-coarse:size-11" aria-label={`Supprimer le lien ${l.titre}`} onClick={() => agir(`pilote/liens/${l.id}`, "DELETE")}>
                          <Trash2 aria-hidden size={14} />
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null;
            })}
            <form
              className="grid grid-cols-1 gap-2"
              aria-label="Ajouter un lien utile"
              onSubmit={async (e) => {
                e.preventDefault();
                if (!lien.titre.trim()) return setErreur("Donne un libellé au lien.");
                if (await agir("pilote/liens", "POST", { titre: lien.titre.trim(), url: lien.url.trim() || null, categorie: lien.categorie }))
                  setLien({ ...lien, titre: "", url: "" });
              }}
            >
              <input className="champ compact text-sm" aria-label="Libellé du lien" placeholder="Libellé" value={lien.titre} onChange={(e) => setLien({ ...lien, titre: e.target.value })} />
              <div className="flex gap-2">
                <input className="champ compact text-sm" aria-label="Adresse du lien" placeholder="https://…" value={lien.url} onChange={(e) => setLien({ ...lien, url: e.target.value })} />
                <select className="champ compact !w-auto text-sm" aria-label="Catégorie du lien" value={lien.categorie} onChange={(e) => setLien({ ...lien, categorie: e.target.value })}>
                  {t.categories_liens.map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
                <button type="submit" className="bouton compact !px-3 shrink-0 pointer-coarse:min-w-11" aria-label="Ajouter le lien">
                  <Plus aria-hidden size={16} />
                </button>
              </div>
            </form>
          </section>
        </div>
      </div>
    </div>
  );
}

"use client";

import { CalendarCheck, Download, FileText, NotebookText, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { envoyer, ErreurApi } from "@/lib/client";
import type { ElementPochette, Pochette, TableauEchanges } from "@/lib/types";

const dateCourte = (iso: string) =>
  new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long" }).format(new Date(iso.replace(" ", "T")));
const telecharger = (id: string) => `/api/jarvis/savoirs/fichiers/${id}/contenu?telecharger=1`;
const obsidian = (coffre: string, chemin: string) =>
  `obsidian://open?vault=${encodeURIComponent(coffre)}&file=${encodeURIComponent(chemin)}`;
const pluriel = (n: number, mot: string) => `${n} ${mot}${n > 1 ? "s" : ""}`;

const LIGNE = "flex min-h-11 min-w-0 flex-1 items-center gap-3 rounded-xl px-3 py-2 text-sm transition-colors hover:bg-[var(--verre-fort)]";

function Ligne({ e, coffre }: { e: ElementPochette; coffre: string }) {
  const contenu = (Icone: typeof FileText) => (
    <>
      <Icone aria-hidden size={18} className="texte-doux shrink-0" />
      <span className="flex min-w-0 flex-col">
        <span className="truncate font-semibold">{e.titre}</span>
        {e.detail && <span className="texte-doux truncate text-xs">{e.genre === "tache" ? `pour le ${e.detail}` : e.detail}</span>}
      </span>
    </>
  );
  if (e.genre === "fichier")
    return (
      <li className="flex items-center gap-1">
        <Link href={`/cours?fichier=${e.ref}`} className={LIGNE}>
          {contenu(FileText)}
        </Link>
        <a href={telecharger(e.ref)} className="bouton grid h-11 w-11 shrink-0 place-items-center !p-0" aria-label={`Télécharger ${e.titre}`}>
          <Download aria-hidden size={16} />
        </a>
      </li>
    );
  if (e.genre === "note")
    return (
      <li className="flex">
        <a href={obsidian(coffre, e.ref)} className={LIGNE}>
          {contenu(NotebookText)}
        </a>
      </li>
    );
  return (
    <li className="flex">
      <Link href="/objectifs" className={LIGNE}>
        {contenu(CalendarCheck)}
      </Link>
    </li>
  );
}

function Groupe({ titre, elements, coffre }: { titre: string; elements: ElementPochette[]; coffre: string }) {
  if (elements.length === 0) return null;
  return (
    <div className="flex flex-col gap-1">
      <h3 className="texte-doux text-xs font-bold tracking-widest uppercase">{titre}</h3>
      <ul className="flex flex-col" aria-label={titre}>
        {elements.map((e) => (
          <Ligne key={`${e.genre}-${e.ref}`} e={e} coffre={coffre} />
        ))}
      </ul>
    </div>
  );
}

function CartePochette({ p, coffre, ouverte, retirer }: { p: Pochette; coffre: string; ouverte: boolean; retirer: (id: number) => Promise<void> }) {
  const [confirmer, setConfirmer] = useState(false);
  const de = (genre: ElementPochette["genre"]) => p.elements.filter((e) => e.genre === genre);
  const [fichiers, notes, taches] = [de("fichier"), de("note"), de("tache")];
  const resume = [
    fichiers.length && pluriel(fichiers.length, "fichier"),
    notes.length && pluriel(notes.length, "note"),
    taches.length && pluriel(taches.length, "échéance"),
  ]
    .filter(Boolean)
    .join(", ");
  return (
    <details open={ouverte} className="verre bloc group p-4">
      <summary className="flex min-h-11 cursor-pointer list-none items-center gap-3">
        <span className="flex min-w-0 flex-1 flex-col">
          <span className="truncate text-lg font-extrabold">{p.titre}</span>
          <span className="texte-doux text-xs">
            {dateCourte(p.cree_le)} · {resume || "vide (fichiers retirés de l'index)"}
          </span>
        </span>
      </summary>
      <div className="mt-3 flex flex-col gap-4">
        <Groupe titre="Fichiers de cours" elements={fichiers} coffre={coffre} />
        <Groupe titre="Notes Obsidian" elements={notes} coffre={coffre} />
        <Groupe titre="Échéances" elements={taches} coffre={coffre} />
        <div className="flex flex-wrap items-center gap-2">
          {confirmer ? (
            <>
              <button type="button" className="bouton flex items-center gap-2" onClick={() => retirer(p.id)}>
                <Trash2 aria-hidden size={16} /> Oui, supprimer la pochette
              </button>
              <button type="button" className="bouton" onClick={() => setConfirmer(false)}>
                Garder
              </button>
            </>
          ) : (
            <button type="button" className="bouton flex items-center gap-2" onClick={() => setConfirmer(true)}>
              <Trash2 aria-hidden size={16} /> Supprimer
            </button>
          )}
          <span className="texte-doux text-xs">Seule la pochette disparaît : tes fichiers et tes notes ne bougent pas.</span>
        </div>
      </div>
    </details>
  );
}

/** Pochettes de révision : ce que Jarvis a rassemblé à la demande, du plus récent au plus ancien. */
export default function EchangesVue({ initial }: { initial: TableauEchanges }) {
  const [pochettes, setPochettes] = useState(initial.pochettes);
  const [erreur, setErreur] = useState<string | null>(null);

  async function retirer(id: number) {
    setErreur(null);
    try {
      await envoyer(`echanges/pochettes/${id}`, "DELETE");
      setPochettes((ps) => ps.filter((p) => p.id !== id));
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : "La pochette n'a pas été supprimée.");
    }
  }

  return (
    <div className="flex flex-col gap-4">
      {erreur && (
        <p role="alert" className="text-sm font-semibold" style={{ color: "var(--alerte)" }}>
          {erreur}
        </p>
      )}
      {pochettes.length === 0 ? (
        <section className="verre bloc flex flex-col gap-2 p-5 text-sm">
          <h2 className="text-lg font-extrabold">Aucune pochette pour l&apos;instant</h2>
          <p>
            Demande à Jarvis : « regroupe-moi tout sur AI05, je veux réviser ». Il rassemble ici les fichiers de cours de la matière (toutes années), tes
            notes Obsidian et tes échéances, à ouvrir ou télécharger depuis le PC comme le téléphone.
          </p>
        </section>
      ) : (
        pochettes.map((p, i) => <CartePochette key={p.id} p={p} coffre={initial.coffre} ouverte={i === 0} retirer={retirer} />)
      )}
    </div>
  );
}

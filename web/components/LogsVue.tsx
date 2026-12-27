"use client";

import { Copy, RefreshCw } from "lucide-react";
import { useState } from "react";

import { LigneCommande } from "@/components/BlocCommande";
import { appel, ErreurApi } from "@/lib/client";
import type { EntreeLog, JournalLogs, NiveauLog } from "@/lib/types";

const FILTRES: { cle: NiveauLog | ""; nom: string }[] = [
  { cle: "", nom: "Tout" },
  { cle: "ERROR", nom: "Erreurs" },
  { cle: "WARNING", nom: "Avertissements" },
  { cle: "INFO", nom: "Infos" },
];
const COULEUR: Record<string, string> = { ERROR: "var(--alerte)", CRITICAL: "var(--alerte)", WARNING: "var(--attention)", INFO: "var(--texte-doux)" };
const NOM: Record<string, string> = { ERROR: "Erreur", CRITICAL: "Erreur", WARNING: "Avertissement", INFO: "Info", DEBUG: "Détail" };

// Une entrée telle qu'elle est dans le fichier : c'est ce que Claude lira le mieux.
const texte = (e: EntreeLog) => `${e.date} ${e.niveau} ${e.source} : ${e.message}${e.trace ? `\n${e.trace}` : ""}`;

/** Les 200 dernières entrées du journal, filtre par niveau, Rafraîchir et Copier. */
export default function LogsVue({ initial }: { initial: JournalLogs }) {
  const [journal, setJournal] = useState(initial);
  const [niveau, setNiveau] = useState<NiveauLog | "">("");
  const [info, setInfo] = useState("");
  const [erreur, setErreur] = useState("");

  async function charger(n: NiveauLog | "" = niveau) {
    setErreur("");
    setInfo("");
    try {
      setJournal(await appel<JournalLogs>(`logs${n ? `?niveau=${n}` : ""}`));
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : "Erreur inattendue.");
    }
  }

  async function copier() {
    const lignes = journal.entrees.map(texte).join("\n");
    try {
      await navigator.clipboard.writeText(lignes);
      setInfo(`${journal.entrees.length} ligne${journal.entrees.length > 1 ? "s" : ""} copiée${journal.entrees.length > 1 ? "s" : ""} : colle-les à Claude.`);
    } catch {
      setInfo("Copie impossible ici : sélectionne les lignes à la main.");
    }
  }

  const commandes = initial.commandes ?? [];
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-2">
        <div role="radiogroup" aria-label="Niveau" className="segment">
          {FILTRES.map((f) => (
            <button
              key={f.cle}
              type="button"
              role="radio"
              aria-checked={niveau === f.cle}
              onClick={() => {
                setNiveau(f.cle);
                void charger(f.cle);
              }}
            >
              {f.nom}
            </button>
          ))}
        </div>
        <button type="button" className="bouton flex items-center gap-1.5 text-sm" onClick={() => charger()}>
          <RefreshCw aria-hidden size={15} /> Rafraîchir
        </button>
        <button type="button" className="bouton flex items-center gap-1.5 text-sm" onClick={copier} disabled={journal.entrees.length === 0}>
          <Copy aria-hidden size={15} /> Copier
        </button>
      </div>
      {/* Grand écran : les commandes à gauche, le journal en grand à droite (nombre d'or). */}
      <div className={`grid grid-cols-1 items-start gap-4 ${commandes.length > 0 ? "lg:grid-cols-phi-inverse" : ""}`}>
        {commandes.length > 0 && (
          <details className="verre bloc min-w-0 p-4" open>
            <summary className="flex min-h-11 cursor-pointer items-center text-xs font-bold tracking-widest uppercase texte-doux">Commandes à copier (depuis ton ordinateur)</summary>
            <ul className="mt-2 flex flex-col gap-3" aria-label="Commandes à copier">
              {commandes.map((c) => (
                <LigneCommande key={c.commande} titre={c.titre} commande={c.commande} />
              ))}
            </ul>
          </details>
        )}
        <div className="flex min-w-0 flex-col gap-4">
          <p className="texte-doux text-xs">
            Fichier : <code className="break-all">{journal.fichier}</code> · {journal.entrees.length} entrée{journal.entrees.length > 1 ? "s" : ""}, la plus récente en haut.
          </p>
          {erreur && (
            <p role="alert" className="text-sm" style={{ color: "var(--alerte)" }}>
              {erreur}
            </p>
          )}
          <p role="status" className="text-sm texte-doux empty:hidden">
            {info}
          </p>
          {journal.entrees.length === 0 ? (
            <p className="texte-doux text-sm">Rien dans le journal pour ce filtre.</p>
          ) : (
            <ol className="verre bloc flex flex-col divide-y divide-[var(--bord-verre)] p-2 font-mono text-xs" aria-label="Lignes du journal" reversed>
              {[...journal.entrees].reverse().map((e, i) => (
                <li key={`${e.date}-${i}`} className="flex flex-col gap-1 px-2 py-1.5">
                  <p className="flex flex-wrap gap-x-2">
                    <span className="tabular-nums texte-doux">{e.date}</span>
                    <span className="font-bold" style={{ color: COULEUR[e.niveau] }}>
                      {NOM[e.niveau] ?? e.niveau}
                    </span>
                    <span className="texte-doux">{e.source.replace(/^jarvis\./, "")}</span>
                    <span className="min-w-0 break-words">{e.message}</span>
                  </p>
                  {e.trace && (
                    <details>
                      <summary className="cursor-pointer texte-doux">Trace</summary>
                      <pre className="overflow-x-auto whitespace-pre-wrap">{e.trace}</pre>
                    </details>
                  )}
                </li>
              ))}
            </ol>
          )}
        </div>
      </div>
    </div>
  );
}

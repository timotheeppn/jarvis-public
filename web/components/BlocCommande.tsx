"use client";

import { Check, Copy } from "lucide-react";
import { useState } from "react";

/** Bouton « Copier » d'un texte (commande, sortie) : confirme quelques secondes, ou explique s'il ne peut pas. */
export function BoutonCopier({ texte, nom }: { texte: string; nom: string }) {
  const [etat, setEtat] = useState<"" | "ok" | "non">("");
  async function copier() {
    try {
      await navigator.clipboard.writeText(texte);
      setEtat("ok");
    } catch {
      setEtat("non");
    }
    setTimeout(() => setEtat(""), 2500);
  }
  return (
    <button type="button" className="bouton compact flex shrink-0 items-center gap-1.5 !px-3 text-sm" onClick={copier} aria-label={`Copier ${nom}`}>
      {etat === "ok" ? <Check aria-hidden size={15} /> : <Copy aria-hidden size={15} />}
      {etat === "ok" ? "Copié" : etat === "non" ? "Sélectionne-le" : "Copier"}
    </button>
  );
}

/** Un titre, la commande telle qu'à taper au terminal, et son bouton Copier. */
export function LigneCommande({ titre, commande }: { titre: string; commande: string }) {
  return (
    <li className="flex flex-col gap-1.5">
      <span className="text-sm font-semibold">{titre}</span>
      <span className="flex items-center gap-2">
        <code tabIndex={0} className="min-w-0 flex-1 overflow-x-auto rounded-lg bg-[var(--verre)] px-3 py-2 font-mono text-xs whitespace-nowrap select-all">{commande}</code>
        <BoutonCopier texte={commande} nom={titre} />
      </span>
    </li>
  );
}

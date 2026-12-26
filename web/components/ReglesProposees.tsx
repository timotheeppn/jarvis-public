"use client";

import { Check, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { envoyer, ErreurApi } from "@/lib/client";
import type { RegleProposee } from "@/lib/types";

/** Règles déduites des habitudes : rien ne change tant que Tim n'a pas accepté. */
export default function ReglesProposees({ initial }: { initial: RegleProposee[] }) {
  const [proposees, setProposees] = useState(initial);
  const [envoi, setEnvoi] = useState(false);
  const [message, setMessage] = useState<{ erreur: boolean; texte: string } | null>(null);
  const router = useRouter();

  async function decider(p: RegleProposee, accepter: boolean) {
    setEnvoi(true);
    try {
      const r = await envoyer<{ proposees: RegleProposee[] }>(`regles/proposees/${p.id}`, "POST", { accepter });
      setProposees(r.proposees);
      setMessage({ erreur: false, texte: accepter ? `Règle acceptée : ${p.regle}.` : "Règle refusée : Jarvis ne la reproposera pas." });
      router.refresh();
    } catch (e) {
      setMessage({ erreur: true, texte: e instanceof ErreurApi ? e.message : "Erreur inattendue." });
    } finally {
      setEnvoi(false);
    }
  }

  return (
    <>
      {proposees.length > 0 && (
        <ul className="flex flex-col gap-3" aria-label="Règles proposées">
          {proposees.map((p) => (
            <li key={p.id} className="flex flex-col gap-2 border-t border-[var(--bord-verre)] pt-3 text-sm">
              <h3 className="font-bold">Nouvelle règle ? {p.regle}</h3>
              <p>{p.raison}</p>
              <p className="texte-doux">Aujourd&apos;hui : {p.actuelle}</p>
              <div className="flex flex-wrap gap-2">
                <button type="button" className="bouton bouton-principal flex items-center gap-2" aria-label={`Accepter : ${p.regle}`} disabled={envoi} onClick={() => decider(p, true)}>
                  <Check aria-hidden size={16} /> Accepter
                </button>
                <button type="button" className="bouton flex items-center gap-2" aria-label={`Refuser : ${p.regle}`} disabled={envoi} onClick={() => decider(p, false)}>
                  <X aria-hidden size={16} /> Refuser
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
      {message && (
        <p role={message.erreur ? "alert" : "status"} className="text-sm font-semibold" style={{ color: message.erreur ? "var(--alerte)" : "var(--accent)" }}>
          {message.texte}
        </p>
      )}
    </>
  );
}

"use client";

import { Trash2 } from "lucide-react";
import { useState } from "react";

import { envoyer, ErreurApi } from "@/lib/client";

export const LISTE = "flex flex-col divide-y divide-[var(--bord-verre)]";

/** Écriture sous `racine` ; vrai si elle a réussi. `texte` : le message affiché alors. */
export type Faire = (chemin: string, methode: string, texte: string, corps?: unknown) => Promise<boolean>;
type Message = { erreur: boolean; texte: string } | null;

/** État d'une page de gestion (Automatisations, Ce que Jarvis sait) : chaque écriture renvoie l'état complet. */
export function useGestion<T>(initial: T, racine: string) {
  const [etat, setEtat] = useState(initial);
  const [envoi, setEnvoi] = useState(false);
  const [message, setMessage] = useState<Message>(null);
  const faire: Faire = async (chemin, methode, texte, corps) => {
    setEnvoi(true);
    setMessage(null);
    try {
      setEtat(await envoyer<T>(`${racine}/${chemin}`, methode, corps));
      setMessage({ erreur: false, texte });
      return true;
    } catch (e) {
      setMessage({ erreur: true, texte: e instanceof ErreurApi ? e.message : "Erreur inattendue." });
      return false;
    } finally {
      setEnvoi(false);
    }
  };
  return { etat, envoi, message, setMessage, faire };
}

export function Annonce({ message }: { message: Message }) {
  if (!message) return null;
  return (
    <p role={message.erreur ? "alert" : "status"} className="verre bloc sticky top-2 z-10 p-3 text-sm font-semibold" style={{ background: "var(--fond-1)", color: message.erreur ? "var(--alerte)" : "var(--accent)" }}>
      {message.texte}
    </p>
  );
}

/** Suppression en deux appuis : le premier demande confirmation. */
export function Supprimer({ nom, envoi, supprimer }: { nom: string; envoi: boolean; supprimer: () => void }) {
  const [sur, setSur] = useState(false);
  return (
    <button type="button" className="bouton flex items-center gap-2 text-sm" aria-label={`${sur ? "Confirmer : supprimer" : "Supprimer"} ${nom}`} disabled={envoi} onBlur={() => setSur(false)} onClick={() => (sur ? supprimer() : setSur(true))}>
      <Trash2 aria-hidden size={16} /> {sur ? "Confirmer" : "Supprimer"}
    </button>
  );
}

export function Section({ id, titre, vide, bouton, children }: { id: string; titre: string; vide: string | false; bouton?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="verre bloc flex flex-col gap-2 p-4" aria-labelledby={id}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id={id} className="font-extrabold">
          {titre}
        </h2>
        {bouton}
      </div>
      {vide && <p className="texte-doux text-sm">{vide}</p>}
      {children}
    </section>
  );
}

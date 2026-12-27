"use client";

import { Plus } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { envoyer, ErreurApi } from "@/lib/client";

/**
 * « + Ajouter du temps » dans la carte Concentration et sur sa page : pour une séance faite sans le chrono.
 * Les minutes s'ajoutent au journal du jour choisi (le jour affiché par défaut) ; la page est
 * relue pour mettre la tendance et la courbe à jour.
 */
export default function AjoutConcentration({ dateDefaut }: { dateDefaut: string }) {
  const [ouvert, setOuvert] = useState(false);
  const [minutes, setMinutes] = useState("");
  const [jour, setJour] = useState(dateDefaut);
  const [erreur, setErreur] = useState<string | null>(null);
  const router = useRouter();

  async function valider(e: React.FormEvent) {
    e.preventDefault();
    const n = Number(minutes);
    if (!Number.isInteger(n) || n < 1 || n > 720) return setErreur("Entre 1 et 720 min.");
    try {
      await envoyer("concentration/ajouter", "POST", { minutes: n, date: jour });
      setOuvert(false);
      setMinutes("");
      setErreur(null);
      router.refresh();
    } catch (err) {
      setErreur(err instanceof ErreurApi ? err.message : "Erreur inattendue.");
    }
  }

  if (!ouvert)
    return (
      <button type="button" className="bouton pilule compact !px-3 flex w-fit items-center gap-1 text-xs" onClick={() => setOuvert(true)}>
        <Plus aria-hidden size={14} /> Ajouter du temps
      </button>
    );
  return (
    <form onSubmit={valider} className="flex flex-wrap items-center gap-2" aria-label="Ajouter du temps de concentration">
      <label className="flex items-center gap-1 text-xs">
        <span className="sr-only">Jour</span>
        <input type="date" className="champ compact !w-auto text-sm" value={jour} onChange={(e) => e.target.value && setJour(e.target.value)} />
      </label>
      <label className="flex items-center gap-1 text-xs">
        <span className="sr-only">Minutes de concentration</span>
        <input autoFocus className="champ compact !w-20 text-right text-sm tabular-nums" inputMode="numeric" placeholder="45" value={minutes} onChange={(e) => setMinutes(e.target.value.replace(/\D/g, "").slice(0, 3))} />
        min
      </label>
      <button type="submit" className="bouton bouton-principal compact !px-3 text-xs">
        Ajouter
      </button>
      <button type="button" className="texte-doux text-xs hover:underline pointer-coarse:min-h-11" onClick={() => setOuvert(false)}>
        Annuler
      </button>
      {erreur && (
        <p role="alert" className="w-full text-xs" style={{ color: "var(--alerte)" }}>
          {erreur}
        </p>
      )}
    </form>
  );
}

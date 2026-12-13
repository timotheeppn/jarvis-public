"use client";

import { Plus, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";

import MiniCourbe from "@/components/MiniCourbe";
import { appel, envoyer, ErreurApi } from "@/lib/client";
import type { ListePilotest } from "@/lib/types";

const aujourdhui = () => new Date().toLocaleDateString("sv-SE");
const dateCourte = (iso: string) =>
  new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`));
const nombre = (s: string) => (s.trim() === "" ? null : Number(s.replace(",", ".")));

/** Sessions Pilotest : date, durée, score sur 100 ; courbe des scores. Comptées dans la semaine. */
export default function PilotestSuivi() {
  const [p, setP] = useState<ListePilotest | null>(null);
  const [saisie, setSaisie] = useState({ date: aujourdhui(), duree: "", score: "", notes: "" });
  const [erreur, setErreur] = useState<string | null>(null);
  useEffect(() => {
    appel<ListePilotest>("pilotest").then(setP, () => setErreur("Sessions indisponibles."));
  }, []);
  const agir = async (action: () => Promise<ListePilotest>) => {
    try {
      setP(await action());
      setErreur(null);
      return true;
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : "Action impossible.");
      return false;
    }
  };
  const dernier = p?.scores.at(-1)?.score;
  return (
    <section aria-labelledby="titre-pilotest" className="verre bloc flex flex-col gap-3 p-4">
      <h2 id="titre-pilotest" className="text-xs font-bold tracking-widest uppercase texte-doux">
        Sessions Pilotest
      </h2>
      {p && p.scores.length > 0 && (
        <div className="flex items-end gap-3">
          <p className="flex flex-col">
            <span className="text-3xl font-extrabold tabular-nums">{dernier}</span>
            <span className="texte-doux text-xs">dernier score</span>
          </p>
          <div className="min-w-0 flex-1">
            <MiniCourbe valeurs={p.scores.map((s) => s.score)} />
          </div>
        </div>
      )}
      <form
        className="grid grid-cols-2 gap-2 sm:grid-cols-4"
        aria-label="Ajouter une session Pilotest"
        onSubmit={async (e) => {
          e.preventDefault();
          const ok = await agir(() =>
            envoyer<ListePilotest>("pilotest", "POST", { date: saisie.date, duree_min: nombre(saisie.duree), score: nombre(saisie.score), notes: saisie.notes || null }),
          );
          if (ok) setSaisie({ date: aujourdhui(), duree: "", score: "", notes: "" });
        }}
      >
        <label className="flex flex-col gap-1 text-sm font-semibold">
          Date
          <input className="champ" type="date" required value={saisie.date} onChange={(e) => setSaisie({ ...saisie, date: e.target.value })} />
        </label>
        <label className="flex flex-col gap-1 text-sm font-semibold">
          Durée (min)
          <input className="champ" inputMode="numeric" value={saisie.duree} onChange={(e) => setSaisie({ ...saisie, duree: e.target.value })} />
        </label>
        <label className="flex flex-col gap-1 text-sm font-semibold">
          Score (/100)
          <input className="champ" inputMode="decimal" value={saisie.score} onChange={(e) => setSaisie({ ...saisie, score: e.target.value })} />
        </label>
        <button type="submit" className="bouton bouton-principal flex items-center justify-center gap-2 self-end">
          <Plus aria-hidden size={16} /> Ajouter
        </button>
        <label className="col-span-full flex flex-col gap-1 text-sm font-semibold">
          Note (facultatif)
          <input className="champ" value={saisie.notes} onChange={(e) => setSaisie({ ...saisie, notes: e.target.value })} placeholder="Épreuve, ressenti…" />
        </label>
      </form>
      {erreur && <p role="alert" className="text-sm text-[var(--alerte)]">{erreur}</p>}
      {p && p.sessions.length > 0 && (
        <ul className="flex flex-col text-sm" aria-label="Dernières sessions Pilotest">
          {p.sessions.slice(0, 8).map((s) => (
            <li key={s.id} className="flex items-center gap-2 py-1">
              <span className="w-16 flex-none texte-doux">{dateCourte(s.date)}</span>
              <span className="w-12 flex-none font-bold tabular-nums">{s.score ?? "—"}</span>
              <span className="min-w-0 flex-1 truncate">
                {s.duree_min ? `${s.duree_min} min` : ""} {s.notes ? `· ${s.notes}` : ""}
              </span>
              <button
                type="button"
                className="texte-doux grid place-items-center rounded p-0.5 hover:text-[var(--alerte)] pointer-coarse:size-11"
                aria-label={`Supprimer la session du ${dateCourte(s.date)}`}
                onClick={() => void agir(() => envoyer<ListePilotest>(`pilotest/${s.id}`, "DELETE"))}
              >
                <Trash2 aria-hidden size={14} />
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

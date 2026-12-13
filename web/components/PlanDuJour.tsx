"use client";

import { Check, WandSparkles, X } from "lucide-react";
import { useEffect, useState } from "react";

import BadgePriorite from "@/components/BadgePriorite";
import { appel, envoyer, ErreurApi } from "@/lib/client";
import type { Creneau, PlanJour } from "@/lib/types";

const duree = (debut: string, fin: string) => {
  const [a, b] = [debut, fin].map((h) => Number(h.slice(0, 2)) * 60 + Number(h.slice(3, 5)));
  const m = b - a;
  return m >= 60 ? `${Math.floor(m / 60)} h${m % 60 ? ` ${String(m % 60).padStart(2, "0")}` : ""}` : `${m} min`;
};

/**
 * Plan du jour : le planificateur place les tâches ouvertes dans les créneaux libres (hors
 * rendez-vous et repas), les plus urgentes d'abord. Les sessions partent dans l'app Calendrier.
 * `compact` : pastilles sur une ligne (page Aujourd'hui) ; sinon liste avec les durées et le
 * bouton pour retirer une session. `epure` : cette liste en lignes fines, sans carte (tableau de bord).
 */
export default function PlanDuJour({ jour, compact = false, epure = false }: { jour?: string; compact?: boolean; epure?: boolean }) {
  const chemin = jour ? `plan?date=${jour}` : "plan"; // sans date : aujourd'hui, pour l'API
  const [creneaux, setCreneaux] = useState<Creneau[] | null>(null);
  const [modifiable, setModifiable] = useState(false); // jour passé : plan en lecture seule
  const [occupe, setOccupe] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    appel<PlanJour>(chemin)
      .then((p) => {
        setCreneaux(p.creneaux);
        setModifiable(p.modifiable);
      })
      .catch((e) => setMessage(e instanceof ErreurApi ? e.message : "Erreur inattendue."));
  }, [chemin]);

  async function agir(action: () => Promise<PlanJour | unknown>) {
    setOccupe(true);
    setMessage(null);
    try {
      const r = await action();
      const p = r && typeof r === "object" && "creneaux" in r ? (r as PlanJour) : await appel<PlanJour>(chemin);
      setCreneaux(p.creneaux);
      if (p.erreur) setMessage("Agenda injoignable : plan fait sans les rendez-vous du Calendrier.");
      else if (p.creneaux.length === 0) setMessage("Rien à placer : pas de tâche ouverte ou pas de créneau libre.");
    } catch (e) {
      setMessage(e instanceof ErreurApi ? e.message : "Erreur inattendue.");
    } finally {
      setOccupe(false);
    }
  }

  const planifier = () => agir(() => envoyer<PlanJour>(chemin, "POST"));
  const retirer = (c: Creneau) => agir(() => envoyer(`plan/creneaux/${c.id}`, "DELETE"));
  const fait = (c: Creneau) => c.statut_tache === "fait";

  return (
    <div className="flex w-full flex-col gap-2" role="region" aria-label="Plan du jour">
      <div className="flex flex-wrap items-center gap-2">
        {!compact && <h2 className={epure ? "text-sm font-bold" : "text-lg font-extrabold"}>Plan du jour</h2>}
        {modifiable && (
          <button type="button" className="bouton pilule compact !px-3 flex w-fit items-center gap-1 text-xs pointer-coarse:!min-h-11" onClick={planifier} disabled={occupe} aria-busy={occupe}>
            <WandSparkles aria-hidden size={14} />
            {occupe ? "Je place tes tâches…" : creneaux?.length ? "Refaire le plan" : "Planifier ma journée"}
          </button>
        )}
      </div>
      {message && (
        <p role="status" className="texte-doux text-sm">
          {message}
        </p>
      )}
      {creneaux && creneaux.length > 0 && (
        <ul className={`flex ${compact ? "flex-wrap gap-2" : epure ? "flex-col gap-0.5" : "flex-col gap-1"}`} aria-label="Sessions de travail">
          {creneaux.map((c) => (
            <li
              key={c.id}
              className={
                epure
                  ? "flex min-h-8 min-w-0 items-center gap-2 border-l-2 border-[var(--accent)] pl-2.5 text-[0.8125rem] pointer-coarse:min-h-11"
                  : `flex min-w-0 items-center gap-2 rounded-xl border-l-4 border-[var(--accent)] bg-[var(--verre)] px-3 py-1.5 text-sm ${compact ? "max-w-full" : ""}`
              }
            >
              <span className={epure ? "valeur texte-doux shrink-0 text-[0.7rem] tabular-nums" : "shrink-0 font-bold tabular-nums"}>
                {c.debut}
                {!compact && `–${c.fin}`}
              </span>
              <BadgePriorite priorite={c.priorite} />
              <span className={`min-w-0 truncate ${fait(c) ? "line-through texte-doux" : ""}`}>{c.titre}</span>
              {fait(c) && <Check aria-label="fait" size={14} className="shrink-0" />}
              {!compact && <span className="texte-doux shrink-0 text-xs">{duree(c.debut, c.fin)}</span>}
              {modifiable && !compact && (
                <button
                  type="button"
                  className="texte-doux ml-auto grid shrink-0 place-items-center rounded-lg p-1 hover:text-[var(--alerte)] pointer-coarse:size-11"
                  onClick={() => retirer(c)}
                  disabled={occupe}
                  aria-label={`Retirer « ${c.titre} » du plan`}
                  title="Retirer du plan (la tâche ne sera plus placée aujourd'hui)"
                >
                  <X aria-hidden size={14} />
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { envoyer, ErreurApi } from "@/lib/client";
import type { Tache } from "@/lib/types";

const jourCourt = (iso: string) =>
  new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "short", timeZone: "UTC" }).format(
    new Date(`${iso}T00:00:00Z`),
  );

/** Étiquette d'échéance : retard en rouge, aujourd'hui et demain en ambre, sinon la date. */
function Echeance({ date, jour }: { date: string; jour: string }) {
  const ecart = Math.round((Date.parse(date) - Date.parse(jour)) / 86400000);
  const [texte, couleur] =
    ecart < 0
      ? [`${-ecart} j de retard`, "var(--alerte)"]
      : ecart === 0
        ? ["aujourd'hui", "var(--attention)"]
        : ecart === 1
          ? ["demain", "var(--attention)"]
          : [ecart < 7 ? jourCourt(date).split(" ")[0] : jourCourt(date), "var(--texte-doux)"];
  return (
    <span className="valeur shrink-0 text-[0.7rem] tabular-nums" style={{ color: couleur }}>
      {texte}
    </span>
  );
}

/**
 * Liste de tâches du tableau de bord, épurée : une ligne fine par tâche, sans filet, case à cocher et
 * étiquette d'échéance discrète (seule la couleur de l'étiquette signale le retard). Lignes de 32 px
 * à la souris, 44 px au doigt. Cocher marque la tâche faite puis recharge l'accueil.
 */
export default function ListeTachesTableau({ taches, jour, vide }: { taches: Tache[]; jour: string; vide: string }) {
  const router = useRouter();
  const [faites, setFaites] = useState<Set<number>>(new Set());
  const [erreur, setErreur] = useState<string | null>(null);

  async function cocher(t: Tache) {
    setFaites((s) => new Set(s).add(t.id));
    setErreur(null);
    try {
      await envoyer(`taches/${t.id}`, "PATCH", { fait: true });
      router.refresh();
    } catch (e) {
      setFaites((s) => {
        const n = new Set(s);
        n.delete(t.id);
        return n;
      });
      setErreur(e instanceof ErreurApi ? e.message : "Erreur inattendue.");
    }
  }

  if (!taches.length) return <p className="texte-doux py-3 text-sm">{vide}</p>;
  return (
    <>
      <ul className="flex flex-col">
        {taches.map((t) => {
          const faite = faites.has(t.id);
          return (
            <li key={t.id} className="flex min-h-11 items-center gap-2.5 rounded-lg px-1 hover:bg-[var(--bord-verre)] pointer-fine:min-h-8">
              <label className="flex min-h-11 min-w-0 flex-1 cursor-pointer items-center gap-2.5 pointer-fine:min-h-8">
                <input
                  type="checkbox"
                  className="h-3.5 w-3.5 shrink-0 accent-[var(--accent)]"
                  checked={faite}
                  disabled={faite}
                  onChange={() => void cocher(t)}
                />
                <span className={`truncate text-[0.8125rem] ${faite ? "texte-doux line-through" : ""}`}>{t.titre}</span>
              </label>
              {t.cours && <span className="texte-doux shrink-0 text-[0.7rem]">{t.cours}</span>}
              {t.date_echeance && <Echeance date={t.date_echeance} jour={jour} />}
            </li>
          );
        })}
      </ul>
      {erreur && (
        <p role="alert" className="text-sm" style={{ color: "var(--alerte)" }}>
          {erreur}
        </p>
      )}
    </>
  );
}

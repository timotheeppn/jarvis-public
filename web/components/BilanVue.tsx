"use client";

import { useState } from "react";

import Barres from "@/components/Barres";
import Courbe from "@/components/Courbe";
import SuivisBilan from "@/components/SuivisBilan";
import { euros } from "@/lib/argent";
import { appel, ErreurApi } from "@/lib/client";
import type { Bilan, TotauxBilan } from "@/lib/types";

const duree = (m: number) => {
  const r = Math.round(m);
  return r >= 60 ? `${Math.floor(r / 60)} h ${String(r % 60).padStart(2, "0")}` : `${r} min`;
};
const dateLongue = (iso: string) => new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "long", timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`));

// Évolution par rapport à la période précédente, en texte (pas seulement en couleur).
function Tendance({ actuel, avant }: { actuel: number; avant: number }) {
  if (!avant && !actuel) return null;
  const diff = actuel - avant;
  if (diff === 0) return <span className="texte-doux text-xs">= période précédente</span>;
  const hausse = diff > 0;
  return (
    <span className="text-xs font-semibold" style={{ color: hausse ? "var(--ok)" : "var(--attention)" }}>
      {hausse ? "▲" : "▼"} {duree(Math.abs(diff))} {hausse ? "de plus" : "de moins"} que la période précédente
    </span>
  );
}

function resumeTexte(b: Bilan) {
  const t: TotauxBilan = b.totaux;
  const morceaux = [
    `${duree(t.focus_min)} de concentration`,
    `${duree(t.sport_min)} de sport sur ${t.jours_sport} jour${t.jours_sport > 1 ? "s" : ""}`,
    t.sommeil_moy_min != null ? `${duree(t.sommeil_moy_min)} de sommeil en moyenne` : null,
    t.poids_debut != null && t.poids_fin != null && t.poids_debut !== t.poids_fin
      ? `poids ${t.poids_fin > t.poids_debut ? "en hausse" : "en baisse"} de ${Math.abs(Math.round((t.poids_fin - t.poids_debut) * 10) / 10).toString().replace(".", ",")} kg`
      : null,
    b.objectifs.actifs ? `${b.objectifs.actifs} objectif${b.objectifs.actifs > 1 ? "s" : ""} actif${b.objectifs.actifs > 1 ? "s" : ""}${b.objectifs.en_retard + b.objectifs.depasses ? `, dont ${b.objectifs.en_retard + b.objectifs.depasses} en retard` : ""}` : null,
  ].filter(Boolean);
  return `Du ${dateLongue(b.debut)} au ${dateLongue(b.fin)} : ${morceaux.join(", ")}.`;
}

const moisCourt = (m: string) => new Intl.DateTimeFormat("fr-FR", { month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(`${m}-01T00:00:00Z`));

export default function BilanVue({ initial }: { initial: Bilan }) {
  const [b, setB] = useState(initial);
  const [cache, setCache] = useState<Record<string, Bilan>>({ [initial.periode]: initial });
  const [erreur, setErreur] = useState<string | null>(null);

  async function choisir(periode: "semaine" | "mois") {
    if (cache[periode]) return setB(cache[periode]);
    try {
      const r = await appel<Bilan>(`bilan?periode=${periode}`);
      setCache({ ...cache, [periode]: r });
      setB(r);
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : "Erreur inattendue.");
    }
  }

  const t = b.totaux;
  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div
          role="radiogroup"
          aria-label="Période"
          className="segment"
          onKeyDown={(e) => {
            if (["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(e.key)) {
              e.preventDefault();
              void choisir(b.periode === "semaine" ? "mois" : "semaine");
            }
          }}
        >
          {(["semaine", "mois"] as const).map((p) => (
            <button key={p} type="button" role="radio" aria-checked={b.periode === p} tabIndex={b.periode === p ? 0 : -1} onClick={() => choisir(p)}>
              {p === "semaine" ? "7 jours" : "30 jours"}
            </button>
          ))}
        </div>
        <p className="texte-doux text-sm" aria-live="polite">
          Du {dateLongue(b.debut)} au {dateLongue(b.fin)}
        </p>
      </div>
      {erreur && (
        <p role="alert" className="text-sm" style={{ color: "var(--alerte)" }}>
          {erreur}
        </p>
      )}

      <p className="verre bloc p-4 text-sm leading-relaxed" data-testid="resume-bilan">
        {resumeTexte(b)}
      </p>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <p className="verre bloc flex flex-col gap-1 p-4">
          <span className="valeur text-2xl font-extrabold tabular-nums">{duree(t.focus_min)}</span>
          <span className="texte-doux text-xs">de concentration</span>
          <Tendance actuel={t.focus_min} avant={b.precedent.focus_min} />
        </p>
        <p className="verre bloc flex flex-col gap-1 p-4">
          <span className="valeur text-2xl font-extrabold tabular-nums">{duree(t.sport_min)}</span>
          <span className="texte-doux text-xs">
            de sport · {t.jours_sport} jour{t.jours_sport > 1 ? "s" : ""} actif{t.jours_sport > 1 ? "s" : ""}
          </span>
          <Tendance actuel={t.sport_min} avant={b.precedent.sport_min} />
        </p>
        <p className="verre bloc flex flex-col gap-1 p-4">
          <span className="text-2xl font-extrabold tabular-nums">{t.sommeil_moy_min != null ? duree(t.sommeil_moy_min) : "—"}</span>
          <span className="texte-doux text-xs">de sommeil en moyenne</span>
        </p>
        <p className="verre bloc flex flex-col gap-1 p-4">
          <span className="text-2xl font-extrabold tabular-nums">{t.poids_fin != null ? `${String(t.poids_fin).replace(".", ",")} kg` : "—"}</span>
          <span className="texte-doux text-xs">
            {t.poids_debut != null && t.poids_fin != null && t.poids_debut !== t.poids_fin
              ? `${t.poids_fin > t.poids_debut ? "+" : "−"}${String(Math.abs(Math.round((t.poids_fin - t.poids_debut) * 10) / 10)).replace(".", ",")} kg sur la période`
              : "poids (dernière pesée)"}
          </span>
        </p>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-phi lg:grid-rows-[auto_1fr]">
        <section className="verre bloc p-5" aria-label="Concentration par jour">
          <Barres grand titre="Concentration par jour" points={b.serie.map((p) => ({ date: p.date, valeur: p.focus_min }))} format={duree} />
        </section>
        {/* Colonne de droite : sur grand écran, elle longe la concentration et le sommeil. */}
        <div className="flex min-w-0 flex-col gap-5 lg:row-span-2">
          <section className="verre bloc p-5" aria-label="Sport par jour">
            <Barres titre="Sport par jour (hors kiné)" couleur="var(--ok)" points={b.serie.map((p) => ({ date: p.date, valeur: p.sport_min }))} format={duree} />
          </section>
          <section className="verre bloc flex flex-col gap-3 p-5" aria-labelledby="titre-objectifs-bilan">
            <h2 id="titre-objectifs-bilan" className="flex items-baseline justify-between text-xs font-bold tracking-widest uppercase texte-doux">
              Objectifs actifs
              {b.objectifs.avancement_moyen != null && <span className="valeur text-base normal-case tracking-normal">{Math.round(b.objectifs.avancement_moyen * 100)} % en moyenne</span>}
            </h2>
            {b.objectifs.liste.length === 0 ? (
              <p className="texte-doux text-sm">Aucun objectif actif.</p>
            ) : (
              <ul className="flex flex-col gap-2" aria-label="Avancement des objectifs">
                {b.objectifs.liste.map((o) => (
                  <li key={o.id} className="grid grid-cols-[minmax(0,1fr)_6rem_3rem] items-center gap-3 text-sm">
                    <span className="truncate">
                      {o.titre}
                      {o.etat !== "ok" && (
                        <span className="ml-2 text-xs font-bold" style={{ color: o.etat === "depasse" ? "var(--alerte)" : "var(--attention)" }}>
                          {o.etat === "depasse" ? "dépassé" : "en retard"}
                        </span>
                      )}
                    </span>
                    <span className="h-1.5 overflow-hidden rounded-full bg-[var(--bord-verre)]" aria-hidden>
                      <span className="barre block h-full rounded-full bg-[var(--accent)]" style={{ width: `${Math.round(o.avancement * 100)}%` }} />
                    </span>
                    <span className="text-right font-bold tabular-nums">{Math.round(o.avancement * 100)} %</span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
        <section className="verre bloc grid grid-cols-1 gap-5 p-5 sm:grid-cols-2" aria-label="Sommeil et poids">
          <Courbe titre="Sommeil" periode={`${b.jours} jours`} couleur="var(--ok)" points={b.serie.map((p) => ({ date: p.date, valeur: p.sommeil_min }))} format={(v) => duree(v)} />
          <Courbe titre="Poids" periode={`${b.jours} jours`} relier points={b.serie.map((p) => ({ date: p.date, valeur: p.poids_kg }))} format={(v) => `${v.toFixed(1).replace(".", ",")} kg`} />
        </section>
        <SuivisBilan suivis={b.suivis} jours={b.jours} />
        <section className="verre bloc flex flex-col gap-3 p-5 lg:col-span-2" aria-labelledby="titre-budget-bilan">
          <h2 id="titre-budget-bilan" className="flex flex-wrap items-baseline justify-between gap-2 text-xs font-bold tracking-widest uppercase texte-doux">
            Argent et projets
            <span className="normal-case tracking-normal">
              <span className="valeur text-base font-extrabold tabular-nums">{euros(b.budget.depense_totale_centimes)}</span> dépensés sur {euros(b.budget.revenus_centimes)} de revenus ce mois · reste {euros(b.budget.epargne_centimes)}
            </span>
          </h2>
          {b.budget.projets.length === 0 ? (
            <p className="texte-doux text-sm">Aucun projet d&apos;épargne : ajoute-en un dans Finances.</p>
          ) : (
            <ul className="grid grid-cols-1 gap-2 md:grid-cols-2" aria-label="Projets d'épargne">
              {b.budget.projets.map((p) => (
                <li key={p.nom} className="grid grid-cols-[7rem_1fr_7rem] items-center gap-3 text-sm">
                  <span className="truncate">{p.nom}</span>
                  <span className="h-2 overflow-hidden rounded-full bg-[var(--bord-verre)]" aria-hidden>
                    <span className="block h-full rounded-full bg-[var(--accent)]" style={{ width: `${Math.min(100, Math.max(0, (100 * p.couvert_centimes) / p.cible_centimes))}%` }} />
                  </span>
                  <span className="texte-doux text-right text-xs">{p.couvert_centimes >= p.cible_centimes ? "atteint" : p.atteint_le ? `prévu ${moisCourt(p.atteint_le)}` : "sans date"}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}

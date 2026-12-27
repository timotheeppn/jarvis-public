"use client";

import { useState } from "react";

import Courbe from "@/components/Courbe";
import type { MesureSante } from "@/lib/types";

const date = (iso: string, options: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat("fr-FR", { ...options, timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`));
const jourLong = (iso: string) => date(iso, { day: "numeric", month: "short", year: "numeric" });
const mois = (iso: string) => date(iso, { month: "short", year: "numeric" });

/** Un point par mois, mois sans relevé compris : la courbe garde une échelle de temps juste. */
function parMois(m: MesureSante) {
  const valeurs = new Map(m.mois.map((p) => [p.periode, p.valeur]));
  const points: { date: string; valeur: number | null }[] = [];
  const fin = m.mois[m.mois.length - 1].periode;
  for (let d = new Date(`${m.mois[0].periode}-01T00:00:00Z`); d.toISOString().slice(0, 7) <= fin; d.setUTCMonth(d.getUTCMonth() + 1)) {
    const cle = d.toISOString().slice(0, 7);
    points.push({ date: `${cle}-01`, valeur: valeurs.get(cle) ?? null });
  }
  return points;
}

/** Mesures importées de l'app Santé : dernières valeurs, évolution par mois et moyennes par an. */
export default function SanteMesures({ mesures }: { mesures: MesureSante[] }) {
  const [choix, setChoix] = useState(mesures[0]?.cle);
  const m = mesures.find((x) => x.cle === choix) ?? mesures[0];
  if (!m) return null;
  const valeur = (v: number, x: MesureSante = m) => `${v.toLocaleString("fr-FR", { maximumFractionDigits: x.decimales })} ${x.unite}`;
  return (
    <section className="verre bloc flex flex-col gap-5 p-5" aria-labelledby="titre-app-sante">
      <div>
        <h2 id="titre-app-sante" className="text-xs font-bold tracking-widest uppercase texte-doux">
          App Santé
        </h2>
        <p className="texte-doux text-sm">Dernières valeurs importées. Touche une mesure pour voir son évolution.</p>
      </div>
      {/* Grand écran : les mesures à gauche, l'évolution de celle choisie en grand à côté (nombre d'or). */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-phi-inverse">
        <div className="grid h-fit grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-2" role="group" aria-label="Mesures">
          {mesures.map((x) => (
            <button
              key={x.cle}
              type="button"
              aria-pressed={x.cle === m.cle}
              onClick={() => setChoix(x.cle)}
              className="flex min-w-0 flex-col items-start rounded-xl border bg-[var(--verre)] px-3 py-2 text-left"
              style={{ borderColor: x.cle === m.cle ? "var(--accent)" : "var(--bord-verre)" }}
            >
              <span className="text-xs font-semibold">{x.nom}</span>
              <span className="valeur font-extrabold tabular-nums">{valeur(x.derniere.valeur, x)}</span>
              <span className="texte-doux text-xs">{jourLong(x.derniere.date)}</span>
            </button>
          ))}
        </div>
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-1 xl:grid-cols-phi">
          <div className="flex min-w-0 flex-col gap-1">
            <Courbe titre={`${m.nom}, par mois`} periode={`${m.mois.length} mois`} relier points={parMois(m)} format={valeur} formatDate={mois} />
            <p className="texte-doux text-xs">Moyenne par jour mesuré. Dernière source : {m.derniere.source}.</p>
          </div>
          <table className="h-fit w-full text-sm">
            <caption className="texte-doux pb-1 text-left text-xs font-bold tracking-widest uppercase">{m.nom}, par an</caption>
            <thead className="texte-doux text-left text-xs">
              <tr>
                <th className="py-1 font-semibold">Année</th>
                <th className="py-1 text-right font-semibold">Moyenne par jour</th>
                <th className="py-1 text-right font-semibold">Jours</th>
              </tr>
            </thead>
            <tbody>
              {[...m.annees].reverse().map((a) => (
                <tr key={a.periode} className="border-t border-[var(--bord-verre)]">
                  <td className="py-1.5">{a.periode}</td>
                  <td className="py-1.5 text-right font-bold tabular-nums">{valeur(a.valeur)}</td>
                  <td className="texte-doux py-1.5 text-right tabular-nums">{a.jours}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}

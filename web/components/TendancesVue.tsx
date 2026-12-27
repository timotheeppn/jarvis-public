import ReglesProposees from "@/components/ReglesProposees";
import type { Tendances } from "@/lib/types";

/** Bilan : cibles de la semaine, semaines passées, ce que Jarvis en déduit et règles à valider. */
export default function TendancesVue({ t }: { t: Tendances }) {
  const passees = t.semaines.slice(0, -1).filter((s) => !s.vide);
  const actuelle = t.semaines[t.semaines.length - 1];
  const phrases = [...t.constats, ...t.habitudes];
  return (
    <section className="verre bloc flex flex-col gap-4 p-5" aria-labelledby="titre-tendances">
      <h2 id="titre-tendances" className="font-extrabold">
        Tes cibles et tes tendances
      </h2>
      <ul className="grid grid-cols-1 gap-4 sm:grid-cols-2" aria-label="Cibles de la semaine">
        {actuelle.compteurs.map((c) => {
          const suite = passees.flatMap((s) => s.compteurs.filter((x) => x.code === c.code));
          const tenues = suite.filter((x) => x.atteint).length;
          return (
            <li key={c.code} className="flex min-w-0 flex-col gap-0.5">
              <span className="texte-doux text-sm">{c.nom}</span>
              <span className="flex flex-wrap items-baseline gap-x-2 text-lg font-bold tabular-nums" style={c.atteint ? { color: "var(--ok)" } : undefined}>
                <span className="whitespace-nowrap">{c.fait}</span> <span className="texte-doux text-sm font-normal whitespace-nowrap">sur {c.cible}</span>
              </span>
              {suite.length > 0 && (
                <span className="texte-doux text-xs">
                  Cible tenue {tenues} semaine{tenues > 1 ? "s" : ""} sur {suite.length}
                </span>
              )}
            </li>
          );
        })}
      </ul>
      {t.correction && <p className="font-semibold">{t.correction}</p>}
      {phrases.length > 0 ? (
        <ul className="flex list-disc flex-col gap-1 pl-5 text-sm" aria-label="Ce que Jarvis remarque">
          {phrases.map((p) => (
            <li key={p}>{p}</li>
          ))}
        </ul>
      ) : (
        passees.length < 3 && <p className="texte-doux text-sm">Jarvis compare tes semaines dès que trois ont été notées.</p>
      )}
      <ReglesProposees initial={t.proposees} />
    </section>
  );
}

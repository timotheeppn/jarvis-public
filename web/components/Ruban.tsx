import { bornes, decouper, heure, type Moment } from "@/lib/ecran";

/** La journée à l'échelle : sessions pleines, rendez-vous cernés, passé estompé, repère de l'instant. */
export default function Ruban({ moments, minute }: { moments: Moment[]; minute: number }) {
  const [debut, fin] = bornes(moments, minute);
  const pct = (m: number) => `${(m / (fin - debut)) * 100}%`;
  const heures = Array.from({ length: (fin - debut) / 60 + 1 }, (_, i) => debut / 60 + i);
  const deuxRangs = moments.some((m) => m.rang === 1);
  return (
    <section aria-label="Ma journée" className="ecran-ruban">
      <ol className="relative h-12">
        {moments.map((m) => {
          const { uv, texte } = decouper(m.titre);
          return (
            <li
              key={`${m.debut}-${m.titre}`}
              className="moment"
              data-etat={m.fin <= minute ? "passe" : m.debut <= minute ? "encours" : "avenir"}
              data-rdv={m.rdv || undefined}
              style={{ left: pct(m.debut - debut), width: `calc(${pct(m.fin - m.debut)} - 2px)`, top: m.rang ? "50%" : 0, height: deuxRangs ? "calc(50% - 1px)" : "100%" }}
            >
              <span className="sr-only">
                De {heure(m.debut)} à {heure(m.fin)} : {m.titre}
              </span>
              <span aria-hidden className="block truncate text-sm font-semibold">
                {uv ?? texte}
              </span>
              {uv && !deuxRangs && (
                <span aria-hidden className="block truncate text-[13px]">
                  {texte}
                </span>
              )}
            </li>
          );
        })}
      </ol>
      <div aria-hidden className="heures relative h-5 text-xs tabular-nums">
        {heures.map((h, i) => (
          <span key={h} className={`texte-doux absolute top-1 whitespace-nowrap ${i % 3 ? "fine" : ""}`} style={{ left: pct(h * 60 - debut), transform: `translateX(${i === 0 ? "0" : i === heures.length - 1 ? "-100%" : "-50%"})` }}>
            {h} h
          </span>
        ))}
      </div>
      <span aria-hidden className="aiguille" style={{ left: pct(minute - debut) }} />
    </section>
  );
}

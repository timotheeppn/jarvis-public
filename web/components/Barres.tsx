// Histogramme SVG maison : une barre par jour, axe des valeurs lisible, résumé texte accessible.
// `grand` : dans la grande colonne (nombre d'or), le dessin est agrandi ; les légendes gardent la taille des petits graphes.
type Point = { date: string; valeur: number };

export default function Barres({ points, titre, format, couleur = "var(--accent)", grand = false }: { points: Point[]; titre: string; format: (v: number) => string; couleur?: string; grand?: boolean }) {
  const legende = grand ? "lg:text-[5.6px]" : "";
  const L = 320;
  const H = grand ? 108 : 130;
  const max = Math.max(...points.map((p) => p.valeur), 0);
  const valeursAxe = [0, 0.5, 1].map((f) => max * f);
  // Marge gauche à la mesure du plus long libellé (« 2 h 17 ») : chasse fixe, environ 5,4 par signe en corps 9.
  const m = { g: Math.max(...valeursAxe.map((v) => format(v).length)) * 5.6 + 6, d: 4, h: 8, b: 18 };
  const total = points.reduce((t, p) => t + p.valeur, 0);
  const pas = (L - m.g - m.d) / Math.max(points.length, 1);
  const largeur = Math.max(Math.min(pas * 0.7, 26), 2);
  const y = (v: number) => m.h + (1 - (max ? v / max : 0)) * (H - m.h - m.b);
  const jour = (iso: string, long = false) =>
    new Intl.DateTimeFormat("fr-FR", long ? { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" } : points.length <= 7 ? { weekday: "narrow", timeZone: "UTC" } : { day: "numeric", timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`));
  const meilleur = points.reduce((a, p) => (p.valeur > a.valeur ? p : a), points[0]);
  const resume = max
    ? `${titre} : ${format(total)} au total sur ${points.length} jours, maximum ${format(max)} le ${jour(meilleur.date, true)}.`
    : `${titre} : rien sur ${points.length} jours.`;
  const etiquettes = points.length <= 7 ? points.map((_, i) => i) : points.map((_, i) => i).filter((i) => i % 5 === 0 || i === points.length - 1);
  return (
    <figure className="flex flex-col gap-2">
      <figcaption className="flex items-baseline justify-between gap-2">
        <span className="text-xs font-bold tracking-widest uppercase texte-doux">{titre}</span>
        <span className="valeur font-extrabold tabular-nums">{format(total)}</span>
      </figcaption>
      <svg viewBox={`0 0 ${L} ${H}`} className="w-full" role="img" aria-label={resume}>
        {valeursAxe.map((v, i) => (
          <g key={i}>
            <line x1={m.g} x2={L - m.d} y1={y(v)} y2={y(v)} stroke="var(--bord-verre)" strokeDasharray={i ? "2 4" : undefined} />
            {max > 0 && (
              <text x={m.g - 4} y={y(v) + 3} textAnchor="end" fontSize="9" fill="var(--texte-doux)" className={`tabular-nums ${legende}`}>
                {format(v)}
              </text>
            )}
          </g>
        ))}
        {points.map((p, i) => {
          const x = m.g + i * pas + (pas - largeur) / 2;
          const h = H - m.b - y(p.valeur);
          return (
            <rect key={p.date} x={x} y={y(p.valeur)} width={largeur} height={Math.max(h, p.valeur ? 1 : 0)} rx={Math.min(3, largeur / 2)} fill={couleur} opacity={p.valeur ? 0.9 : 0}>
              <title>{`${jour(p.date, true)} : ${format(p.valeur)}`}</title>
            </rect>
          );
        })}
        {etiquettes.map((i) => (
          <text key={i} x={m.g + i * pas + pas / 2} y={H - 4} textAnchor="middle" fontSize="9" fill="var(--texte-doux)" className={legende}>
            {jour(points[i].date)}
          </text>
        ))}
      </svg>
    </figure>
  );
}

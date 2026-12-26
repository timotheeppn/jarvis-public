// Petite courbe SVG maison : points reliés, valeurs min et max lisibles, résumé texte pour les lecteurs d'écran.
// `relier` : les jours sans donnée ne coupent pas la ligne (mesures irrégulières, comme le poids).
// `formatDate` : dates des deux bouts, quand un point n'est pas un jour (moyennes par mois).
// `onChoisir` : un clic sur un jour le sélectionne (saisie après coup) ; `choisie` le marque.
type Point = { date: string; valeur: number | null };

export default function Courbe({
  points,
  titre,
  format,
  couleur = "var(--accent)",
  periode = "14 jours",
  relier = false,
  onChoisir,
  choisie,
  formatDate,
}: {
  points: Point[];
  titre: string;
  format: (v: number) => string;
  couleur?: string;
  periode?: string;
  relier?: boolean;
  onChoisir?: (date: string) => void;
  choisie?: string;
  formatDate?: (iso: string) => string;
}) {
  const valeurs = points.map((p) => p.valeur).filter((v): v is number => v !== null);
  const L = 280;
  const H = 90;
  const marge = { g: 4, d: 4, h: 14, b: 18 };
  if (valeurs.length === 0) {
    return (
      <figure className="flex flex-col gap-2">
        <figcaption className="text-xs font-bold tracking-widest uppercase texte-doux">{titre}</figcaption>
        <p className="texte-doux text-sm">Aucune donnée sur {periode}.</p>
      </figure>
    );
  }
  const min = Math.min(...valeurs);
  const max = Math.max(...valeurs);
  const ecart = max - min || 1;
  const x = (i: number) => marge.g + (i * (L - marge.g - marge.d)) / Math.max(points.length - 1, 1);
  // Valeurs toutes égales : ligne au milieu plutôt que collée en bas.
  const y = (v: number) => marge.h + (min === max ? 0.5 : 1 - (v - min) / ecart) * (H - marge.h - marge.b);
  // Segments continus (un jour sans donnée coupe la ligne)
  const segments: string[] = [];
  let courant = "";
  points.forEach((p, i) => {
    if (p.valeur === null) {
      if (relier) return;
      if (courant) segments.push(courant);
      courant = "";
      return;
    }
    courant += `${courant ? "L" : "M"}${x(i).toFixed(1)},${y(p.valeur).toFixed(1)} `;
  });
  if (courant) segments.push(courant);
  const dernier = [...points].reverse().find((p) => p.valeur !== null)!;
  // Année affichée seulement si la courbe en couvre plusieurs (historique de pesées).
  const avecAnnee = points[0].date.slice(0, 4) !== points[points.length - 1].date.slice(0, 4);
  const jour = (iso: string) =>
    formatDate?.(iso) ??
    new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", year: avecAnnee ? "2-digit" : undefined, timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`));
  const resume = `${titre} sur ${periode} : dernier ${format(dernier.valeur!)}, minimum ${format(min)}, maximum ${format(max)}.`;
  return (
    <figure className="flex flex-col gap-2">
      <figcaption className="flex items-baseline justify-between gap-2">
        <span className="text-xs font-bold tracking-widest uppercase texte-doux">{titre}</span>
        <span className="valeur font-extrabold tabular-nums">{format(dernier.valeur!)}</span>
      </figcaption>
      <svg viewBox={`0 0 ${L} ${H}`} className="w-full" role="img" aria-label={resume}>
        <line x1={marge.g} x2={L - marge.d} y1={y(max)} y2={y(max)} stroke="var(--bord-verre)" strokeDasharray="2 4" />
        {min !== max && <line x1={marge.g} x2={L - marge.d} y1={y(min)} y2={y(min)} stroke="var(--bord-verre)" strokeDasharray="2 4" />}
        <text x={L - marge.d} y={y(max) - 3} textAnchor="end" fontSize="9" fill="var(--texte-doux)" className="tabular-nums">
          {format(max)}
        </text>
        {/* Au-dessus de sa ligne : en dessous, l'étiquette tombait sur la date de fin. Une seule si min = max. */}
        {min !== max && (
          <text x={L - marge.d} y={y(min) - 3} textAnchor="end" fontSize="9" fill="var(--texte-doux)" className="tabular-nums">
            {format(min)}
          </text>
        )}
        {segments.map((d, i) => (
          <path key={i} d={d} fill="none" stroke={couleur} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
        ))}
        {points.map((p, i) =>
          p.valeur === null ? null : <circle key={p.date} cx={x(i)} cy={y(p.valeur)} r={i === points.length - 1 ? 3.2 : 2} fill={couleur} />,
        )}
        {points.findIndex((p) => p.date === choisie) >= 0 && (
          <line
            x1={x(points.findIndex((p) => p.date === choisie))}
            x2={x(points.findIndex((p) => p.date === choisie))}
            y1={marge.h - 4}
            y2={H - marge.b + 2}
            stroke={couleur}
            strokeOpacity="0.5"
            strokeDasharray="3 3"
          />
        )}
        {/* Zones de clic, une par jour (le formulaire à côté reste le moyen accessible au clavier). */}
        {onChoisir &&
          points.map((p, i) => {
            const pas = (L - marge.g - marge.d) / Math.max(points.length - 1, 1);
            return (
              <rect
                key={`zone-${p.date}`}
                x={x(i) - pas / 2}
                y={0}
                width={pas}
                height={H}
                fill="transparent"
                className="cursor-pointer"
                aria-hidden
                onClick={() => onChoisir(p.date)}
              >
                <title>{jour(p.date)}</title>
              </rect>
            );
          })}
        <text x={marge.g} y={H - 4} fontSize="9" fill="var(--texte-doux)">
          {jour(points[0].date)}
        </text>
        <text x={L - marge.d} y={H - 4} textAnchor="end" fontSize="9" fill="var(--texte-doux)">
          {jour(points[points.length - 1].date)}
        </text>
      </svg>
    </figure>
  );
}

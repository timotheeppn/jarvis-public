/**
 * Courbe minuscule pour les cartes : ligne de la série, ligne pointillée de la cible.
 * Décorative (`aria-hidden`) : la carte porte toujours la même information en texte. `etiree` : prend la hauteur disponible.
 */
export default function MiniCourbe({ valeurs, cible, couleur = "var(--accent)", hauteur = 44, etiree = false }: { valeurs: (number | null)[]; cible?: number; couleur?: string; hauteur?: number; etiree?: boolean }) {
  const L = 160;
  const connues = valeurs.filter((v): v is number => v !== null);
  if (connues.length < 2) return <div style={{ height: hauteur }} className="texte-doux flex items-center text-xs">Pas assez de données pour une courbe.</div>;
  const toutes = cible !== undefined ? [...connues, cible] : connues;
  const min = Math.min(...toutes);
  const max = Math.max(...toutes);
  const ecart = max - min || 1;
  const x = (i: number) => (i * L) / Math.max(valeurs.length - 1, 1);
  const y = (v: number) => 3 + (1 - (v - min) / ecart) * (hauteur - 6);
  let d = "";
  valeurs.forEach((v, i) => {
    if (v === null) return;
    d += `${d ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)} `;
  });
  // Dernier point dessiné comme un trait de longueur nulle : rond malgré l'étirement du SVG.
  const dernier = valeurs.length - 1 - [...valeurs].reverse().findIndex((v) => v !== null);
  return (
    <svg viewBox={`0 0 ${L} ${hauteur}`} preserveAspectRatio="none" className={`w-full overflow-visible ${etiree ? "min-h-0 flex-1" : ""}`} style={etiree ? undefined : { height: hauteur }} aria-hidden>
      {cible !== undefined && <line x1="0" x2={L} y1={y(cible)} y2={y(cible)} stroke="var(--texte-doux)" strokeDasharray="3 3" strokeWidth="1" vectorEffect="non-scaling-stroke" />}
      <path d={d} fill="none" stroke={couleur} strokeWidth="1.75" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
      <path d={`M${x(dernier).toFixed(1)},${y(valeurs[dernier]!).toFixed(1)}h0`} stroke={couleur} strokeWidth="6" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

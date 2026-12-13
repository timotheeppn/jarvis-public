// Lecture des saisies libres de la page Sport (durée d'une nuit, pesées collées).

/** « 7h30 », « 7:30 », « 7 h », « 7,5 » (heures) → minutes ; null si illisible. */
export function lireDuree(texte: string): number | null {
  const t = texte.trim().toLowerCase().replace(/\s+/g, "");
  const hm = /^(\d{1,2})[h:](\d{0,2})$/.exec(t);
  if (hm) return Number(hm[1]) * 60 + (hm[2] ? Number(hm[2]) : 0);
  const n = Number(t.replace(",", "."));
  return t && !Number.isNaN(n) ? Math.round(n * 60) : null;
}

/** « 12/03/2025 », « 12/03/25 », « 2025-03-12 » → AAAA-MM-JJ ; null si illisible. */
export function lireDate(texte: string): string | null {
  const t = texte.trim();
  if (/^\d{4}-\d{2}-\d{2}$/.test(t)) return t;
  const m = /^(\d{1,2})[/.-](\d{1,2})[/.-](\d{2}|\d{4})$/.exec(t);
  if (!m) return null;
  const an = m[3].length === 2 ? `20${m[3]}` : m[3];
  return `${an}-${m[2].padStart(2, "0")}-${m[1].padStart(2, "0")}`;
}

/** Lignes « date poids » (séparées par espace, tabulation ou point-virgule) → pesées ; lignes illisibles à part. */
export function lirePesees(texte: string): { pesees: { date: string; poids: number }[]; illisibles: string[] } {
  const pesees: { date: string; poids: number }[] = [];
  const illisibles: string[] = [];
  for (const ligne of texte.split("\n").map((l) => l.trim()).filter(Boolean)) {
    const morceaux = ligne.split(/[\s;]+/).filter(Boolean);
    const date = morceaux.length >= 2 ? lireDate(morceaux[0]) : null;
    const poids = morceaux.length >= 2 ? Number(morceaux[1].replace(",", ".").replace(/kg$/i, "")) : NaN;
    if (date && !Number.isNaN(poids)) pesees.push({ date, poids });
    else illisibles.push(ligne);
  }
  return { pesees, illisibles };
}

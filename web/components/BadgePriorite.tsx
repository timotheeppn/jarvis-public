/** Étiquette de priorité : P1 (urgent), P2, P3 (par défaut). Le planificateur place les P1 d'abord
 * à échéance égale. */
const COULEURS: Record<number, string> = { 1: "var(--alerte)", 2: "var(--attention)", 3: "var(--texte-doux)" };

export default function BadgePriorite({ priorite }: { priorite: number | null | undefined }) {
  const p = priorite && priorite >= 1 && priorite <= 3 ? priorite : 3;
  return (
    <span
      className="inline-grid shrink-0 place-items-center rounded-md border px-1 text-[0.65rem] leading-4 font-bold tabular-nums"
      style={{ color: COULEURS[p], borderColor: COULEURS[p] }}
      title={`Priorité ${p}`}
      aria-label={`priorité ${p}`}
    >
      P{p}
    </span>
  );
}

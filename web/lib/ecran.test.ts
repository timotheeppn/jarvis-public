import { expect, test } from "@playwright/test";

import { aVenir, bornes, decouper, momentsDuJour, trierTaches } from "./ecran";
import type { AgendaEvenements, PlanJour, Tache } from "./types";

const JOUR = "2026-12-21";

test("titre découpé en matière, texte et durée", () => {
  expect(decouper("AI05 · Reprendre les erreurs (1 h 30)")).toEqual({ uv: "AI05", texte: "Reprendre les erreurs", temps: "1 h 30" });
  expect(decouper("LH16 · 15 min d'anglais (lecture ou écoute)")).toEqual({ uv: "LH16", texte: "15 min d'anglais (lecture ou écoute)", temps: null });
  expect(decouper("Appeler le garage")).toEqual({ uv: null, texte: "Appeler le garage", temps: null });
});

test("moments : sessions sans doublon de l'agenda, chevauchement au second rang, nuit coupée", () => {
  const plan = { creneaux: [{ titre: "Session", debut: "17:40", fin: "18:20" }] } as PlanJour;
  const evenements = [
    { uid: "jarvis-plan-1@jarvis", titre: "▸ Session", debut: `${JOUR}T17:40`, fin: `${JOUR}T18:20` },
    { uid: "a", titre: "Dentiste", debut: `${JOUR}T18:00`, fin: `${JOUR}T19:00` },
    { uid: "b", titre: "Soirée", debut: `${JOUR}T22:00`, fin: "2026-12-22T01:00" },
    { uid: "c", titre: "Demain", debut: "2026-12-22T09:00", fin: "2026-12-22T10:00" },
  ].map((e) => ({ ...e, lieu: null, journee: false }));
  const moments = momentsDuJour(plan, { actif: true, erreur: null, evenements } as AgendaEvenements, JOUR);
  expect(moments.map((m) => [m.titre, m.debut, m.fin, m.rang])).toEqual([
    ["Session", 1060, 1100, 0],
    ["Dentiste", 1080, 1140, 1],
    ["Soirée", 1320, 1440, 0],
  ]);
  expect(bornes(moments, 700)).toEqual([480, 1440]);
  expect(bornes([], 6 * 60 + 20)).toEqual([360, 1320]);
});

test("tâches : du jour à part des retards importants, examen passé écarté", () => {
  const t = (id: number, date_echeance: string | null, plus: Partial<Tache> = {}): Tache => ({ id, titre: `T${id}`, statut: "todo", date_echeance, ...plus });
  const { jour, retard } = trierTaches(
    [t(1, "2026-12-12", { important: true }), t(2, JOUR), t(3, "2026-12-20", { important: true }), t(4, null), t(5, null, { priorite: 1 }), t(6, "2026-12-19", { genre: "examen", important: true }), t(8, "2026-12-11"), t(7, JOUR, { statut: "fait" })],
    JOUR,
  );
  expect(jour.map((x) => x.id)).toEqual([5, 2]);
  expect(retard.map((x) => x.id)).toEqual([3, 1]);
});

test("échéances : matière du cours, sinon lue dans le titre", () => {
  const d = (id: number, titre: string, cours: string | null, jours_restants: number) => ({ id, titre, cours, jours_restants, genre: "examen", date: "", important: true });
  expect(aVenir([d(1, "Final  14h", "AI05", 16), d(2, "AI38 final 17:45", null, 23), d(3, "Passé", null, -2)])).toEqual([
    { id: 1, uv: "AI05", texte: "Final 14h", jours: 16 },
    { id: 2, uv: "AI38", texte: "Final 17:45", jours: 23 },
  ]);
});

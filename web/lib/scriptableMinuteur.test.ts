import { readFileSync } from "node:fs";
import { join } from "node:path";
import vm from "node:vm";

import { expect, test } from "@playwright/test";

// Le script Scriptable (scripts/scriptable/jarvis-minuteur.js) tourne sur l'iPhone ; ici on
// charge sa logique pure hors de Scriptable (pas de `Script` : il exporte ses fonctions).
const code = readFileSync(join(__dirname, "../../scripts/scriptable/jarvis-minuteur.js"), "utf8");
const module_: { exports: Record<string, (...a: any[]) => any> } = { exports: {} };
vm.runInNewContext(`(async () => {\n${code}\n})()`, { module: module_, Date, JSON, Math, String, Array });
const m = module_.exports;

const H = (h: string) => new Date(`2026-12-12T${h}`).getTime(); // heure locale

test("Pomodoro : fin prévue, sonnerie et séance plafonnée à la durée choisie", () => {
  const e = m.demarrer(m.etatVide(), H("15:01:37"), "pomodoro", 25, "ecole");
  expect(m.finPrevue(e.active)).toBe(H("15:26:37"));
  expect(m.aSonne(e, H("15:20:00"))).toBe(false);
  expect(m.aSonne(e, H("15:26:37"))).toBe(true);
  const { etat, seance } = m.terminer(e, H("16:40:00")); // widget rafraîchi bien après
  expect(seance).toEqual({ debutMs: H("15:01:37"), minutes: 25, domaine: "ecole" });
  expect(etat.active).toBeNull();
  expect(etat.derniere).toEqual({ minutes: 25, domaine: "ecole", finiMs: H("16:40:00") });
  expect(etat.attente).toHaveLength(1);
  expect(m.corpsSeance(seance)).toEqual({ minutes: 25, domaine: "ecole", debut: "2026-12-12T15:01:37" });
});

test("pause : le temps s'arrête, la fin recule d'autant, la sonnerie attend", () => {
  let e = m.demarrer(m.etatVide(), H("10:00:00"), "pomodoro", 25, "pilote");
  e = m.mettreEnPause(e, H("10:10:00"));
  expect(m.finPrevue(e.active)).toBeNull(); // pas d'alerte pendant la pause
  expect(m.resteMs(e.active, H("10:40:00"))).toBe(15 * 60000); // figé
  expect(m.aSonne(e, H("10:40:00"))).toBe(false);
  e = m.reprendre(e, H("10:30:00")); // 20 min de pause
  expect(m.finPrevue(e.active)).toBe(H("10:45:00"));
  expect(m.ecouleMs(e.active, H("10:35:00"))).toBe(15 * 60000);
  expect(m.terminer(e, H("10:35:30")).seance.minutes).toBe(15); // pause non comptée
  // Terminer pendant une pause : seul le temps travaillé compte.
  const enPause = m.mettreEnPause(m.demarrer(m.etatVide(), H("09:00:00"), "chrono", null, "ecole"), H("09:40:00"));
  expect(m.terminer(enPause, H("11:00:00")).seance.minutes).toBe(40);
});

test("chrono libre : minutes entières, rien sous une minute", () => {
  const e = m.demarrer(m.etatVide(), H("09:00:00"), "chrono", null, "pilote");
  expect(m.finPrevue(e.active)).toBeNull();
  expect(m.terminer(e, H("10:12:59")).seance.minutes).toBe(72);
  const court = m.terminer(e, H("09:00:50"));
  expect(court.seance).toBeNull();
  expect(court.etat.attente).toEqual([]);
});

test("pause de 5 min, annulation", () => {
  const e = m.commencerRepos({ ...m.etatVide(), derniere: { minutes: 25 } }, H("12:00:00"));
  expect(e.repos).toEqual({ finMs: H("12:05:00") });
  expect(e.derniere).toBeNull();
  expect(m.annuler(m.demarrer(e, H("12:06:00"), "pomodoro", 25, "ecole"))).toMatchObject({ active: null, repos: null });
});

test("envoi : on retire ce qui est enregistré ou refusé, on garde le reste", () => {
  expect([201, 200, 422, 403, 404, 500, 0].map(m.apresEnvoi)).toEqual([
    "retirer", "retirer", "retirer", "garder", "garder", "garder", "garder",
  ]);
  const e = { ...m.etatVide(), attente: [{ debutMs: 1 }, { debutMs: 2 }, { debutMs: 3 }] };
  expect(m.sansEnvoyees(e, [1, 3]).attente).toEqual([{ debutMs: 2 }]);
});

test("état illisible ou ancien : on repart proprement ; minutes du jour et durées", () => {
  expect(m.lireEtat("{cassé")).toEqual(m.etatVide());
  expect(m.lireEtat('{"attente":null,"domaine":"pilote"}').attente).toEqual([]);
  const ancien = m.lireEtat('{"pause":{"finMs":5}}'); // première version du script
  expect(ancien.repos).toEqual({ finMs: 5 });
  expect("pause" in ancien).toBe(false);
  const e = { ...m.etatVide(), attente: [
    { debutMs: H("08:00:00"), minutes: 25, domaine: "ecole" },
    { debutMs: new Date("2026-12-11T22:00:00").getTime(), minutes: 50, domaine: "ecole" },
  ] };
  expect(m.minutesDuJour(e, H("18:00:00"))).toBe(25);
  expect([25, 60, 75, 125].map(m.duree)).toEqual(["25 min", "1 h", "1 h 15", "2 h 05"]);
});

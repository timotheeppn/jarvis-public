import { expect, test } from "@playwright/test";

import { lireDate, lireDuree, lirePesees } from "./saisieSport";

test("durée d'une nuit : 7h30, 7:30, 8h, 7,5 heures", () => {
  expect(lireDuree("7h30")).toBe(450);
  expect(lireDuree(" 7 h 05 ")).toBe(425);
  expect(lireDuree("7:30")).toBe(450);
  expect(lireDuree("8h")).toBe(480);
  expect(lireDuree("7,5")).toBe(450);
  expect(lireDuree("")).toBeNull();
  expect(lireDuree("beaucoup")).toBeNull();
});

test("dates françaises et ISO", () => {
  expect(lireDate("12/03/2025")).toBe("2025-03-12");
  expect(lireDate("1.6.25")).toBe("2025-06-01");
  expect(lireDate("2025-03-12")).toBe("2025-03-12");
  expect(lireDate("mars")).toBeNull();
});

test("pesées collées depuis un tableur : lignes illisibles mises à part", () => {
  const { pesees, illisibles } = lirePesees("Date\tPoids\n12/03/2025\t74,2\n2025-06-01;73.1 kg\n\n19/06/2025 72,8kg\n");
  expect(pesees).toEqual([
    { date: "2025-03-12", poids: 74.2 },
    { date: "2025-06-01", poids: 73.1 },
    { date: "2025-06-19", poids: 72.8 },
  ]);
  expect(illisibles).toEqual(["Date\tPoids"]);
});

import { expect, test } from "@playwright/test";

import { hoteAutorise, lireHotes, origineAutorisee } from "./hotes";

const DEFAUT = lireHotes(undefined);
const TS = lireHotes("127.0.0.1:8520,localhost:8520, Jarvis.Tailnet-ab12.ts.net ");

test("liste par défaut : accès local seulement", () => {
  expect(DEFAUT).toEqual(["127.0.0.1:8520", "localhost:8520"]);
  expect(hoteAutorise("127.0.0.1:8520", DEFAUT)).toBe(true);
  expect(hoteAutorise("LOCALHOST:8520", DEFAUT)).toBe(true);
  expect(hoteAutorise("attaquant.example:8520", DEFAUT)).toBe(false);
  expect(hoteAutorise("127.0.0.1", DEFAUT)).toBe(false);
  expect(hoteAutorise(null, DEFAUT)).toBe(false);
});

test("origines locales : http et https sur le port de la liste", () => {
  expect(origineAutorisee("http://127.0.0.1:8520", DEFAUT)).toBe(true);
  expect(origineAutorisee("https://localhost:8520", DEFAUT)).toBe(true);
  expect(origineAutorisee("http://127.0.0.1:8521", DEFAUT)).toBe(false);
  expect(origineAutorisee("http://127.0.0.1", DEFAUT)).toBe(false);
  expect(origineAutorisee("https://jarvis.tailnet-ab12.ts.net", DEFAUT)).toBe(false);
});

test("hôte sans port : accepté en https sur 443 (tailscale serve)", () => {
  expect(hoteAutorise("jarvis.tailnet-ab12.ts.net", TS)).toBe(true);
  expect(hoteAutorise("jarvis.tailnet-ab12.ts.net:443", TS)).toBe(true);
  expect(hoteAutorise("jarvis.tailnet-ab12.ts.net:8520", TS)).toBe(false);
  expect(origineAutorisee("https://jarvis.tailnet-ab12.ts.net", TS)).toBe(true);
  expect(origineAutorisee("https://jarvis.tailnet-ab12.ts.net:443", TS)).toBe(true);
  expect(origineAutorisee("http://jarvis.tailnet-ab12.ts.net", TS)).toBe(false);
  expect(origineAutorisee("https://jarvis.tailnet-ab12.ts.net:8443", TS)).toBe(false);
  expect(origineAutorisee("https://autre.tailnet-ab12.ts.net", TS)).toBe(false);
});

test("origines malformées ou absentes refusées", () => {
  for (const o of [null, "", "null", "127.0.0.1:8520", "http://127.0.0.1:8520/x", "ftp://127.0.0.1:8520", "http://u@127.0.0.1:8520"]) {
    expect(origineAutorisee(o, DEFAUT), String(o)).toBe(false);
  }
});

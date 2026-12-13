import { readFileSync } from "node:fs";
import { join } from "node:path";
import vm from "node:vm";

import { expect, test } from "@playwright/test";

// Interface du minuteur Scriptable (scripts/scriptable/jarvis-minuteur.js) : la page tourne
// dans une WebView iOS (WebKit). Ici, le test joue le rôle de Scriptable : il affiche l'état,
// reçoit chaque geste de la page et applique la même logique que le script.
const code = readFileSync(join(__dirname, "../../scripts/scriptable/jarvis-minuteur.js"), "utf8");
const contexte: Record<string, unknown> = {
  module: { exports: {} },
  Date,
  JSON,
  Math,
  String,
  Array,
  Notification: class {
    setTriggerDate() {}
    schedule() {}
    static removePending() {}
  },
};
vm.runInNewContext(`(async () => {\n${code}\n})()`, contexte);
contexte.Script = { name: () => "Jarvis Minuteur" };
const m = (contexte.module as { exports: Record<string, (...a: any[]) => any> }).exports;

test("minuteur Scriptable : choisir, lancer, mettre en pause, reprendre, terminer", async ({ page }) => {
  const erreurs: string[] = [];
  page.on("pageerror", (e) => erreurs.push(e.message));
  await page.setContent(m.page());
  let etat = m.etatVide();
  const reseau = { total: 50, enLigne: true };
  const montrer = () => page.evaluate((v) => (window as any).afficher(v), m.vue(etat, reseau));
  const geste = async (nom: RegExp) => {
    const attendu = page.evaluate(() => new Promise((r) => (window as any).attendreAction(r)));
    await page.getByRole("button", { name: nom }).first().click();
    etat = m.agir(etat, await attendu, Date.now());
    await montrer();
  };
  await montrer();
  await expect(page.locator("#temps")).toHaveText("25:00");
  await expect(page.getByText("Jarvis connecté")).toBeVisible();

  await geste(/^Pilote$/);
  await geste(/^50 min$/);
  await expect(page.locator("#temps")).toHaveText("50:00");
  await geste(/Commencer/);
  expect(etat.active).toMatchObject({ domaine: "pilote", mode: "pomodoro", minutes: 50 });
  await expect(page.getByRole("button", { name: /Pause/ })).toBeVisible();

  await geste(/Pause/);
  await expect(page.locator("#etiquette")).toHaveText("En pause · Pilote");
  await geste(/Reprendre/);
  expect(etat.active.pauseDepuisMs).toBeNull();

  etat.active.debutMs -= 12 * 60000; // 12 min de travail
  await montrer();
  await geste(/Terminer/);
  expect(etat.attente).toEqual([expect.objectContaining({ minutes: 12, domaine: "pilote" })]);
  await expect(page.getByText("12 min enregistrées")).toBeVisible();
  await expect(page.locator("#total")).toHaveText("1 h 02"); // 50 chez Jarvis + 12 à envoyer

  // Plein écran : grands chiffres, croix pour sortir.
  await page.locator("#btnPlein").click();
  await expect(page.locator("#mm")).toBeVisible();
  await page.locator("#sortir").click();
  await expect(page.locator("#plein")).toBeHidden();

  // Rien ne sort de l'écran (les pastilles défilent dans leur bande).
  const deborde = await page.evaluate(() =>
    [...document.querySelectorAll("main > *")].filter((e) => e.getBoundingClientRect().right > innerWidth + 1).length,
  );
  expect(deborde).toBe(0);
  expect(erreurs).toEqual([]);
});

test("minuteur Scriptable : annuler demande une seconde touche", async ({ page }) => {
  await page.setContent(m.page());
  let etat = m.demarrer(m.etatVide(), Date.now(), "chrono", null, "ecole");
  await page.evaluate((v) => (window as any).afficher(v), m.vue(etat, { total: null, enLigne: false }));
  await expect(page.getByText("Hors ligne · envoi plus tard")).toBeVisible();
  const attendu = page.evaluate(() => new Promise((r) => (window as any).attendreAction(r)));
  await page.getByRole("button", { name: "Annuler la séance" }).click();
  await expect(page.getByRole("button", { name: "Toucher encore pour annuler" })).toBeVisible();
  await page.getByRole("button", { name: "Toucher encore pour annuler" }).click();
  etat = m.agir(etat, await attendu, Date.now());
  expect(etat.active).toBeNull();
});

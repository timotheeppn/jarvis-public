import { expect, test } from "./outils";

/** Suivis libres : créer, remplir et arrêter un champ depuis le Journal, le retrouver dans le Bilan. */
test("suivi libre : créé et rempli dans le Journal, visible dans le Bilan", async ({ page, baseURL }, info) => {
  const nom = `Pages ${info.project.name}`; // la base est partagée entre les appareils
  await page.goto("/journal");
  const zone = page.getByRole("region", { name: "Mes suivis" });
  const nouveau = zone.getByRole("button", { name: "Nouveau suivi" });
  if ((await nouveau.getAttribute("aria-expanded")) === "false") await nouveau.click();
  await zone.getByLabel("Nom du suivi").fill(nom);
  await zone.getByLabel("Unité (facultatif)").fill("pages");
  await zone.getByRole("button", { name: "Ajouter" }).click();
  await expect(zone.getByRole("status")).toContainText("ajouté");

  // Valeur refusée : message, rien d'enregistré, la saisie reste à l'écran.
  const champ = zone.getByLabel(`${nom} (pages)`);
  await champ.fill("beaucoup");
  await zone.getByRole("button", { name: "Enregistrer mes suivis" }).click();
  await expect(zone.getByRole("alert")).toContainText("nombre attendu");
  await expect(champ).toHaveValue("beaucoup");
  await champ.fill("12,5");
  await zone.getByRole("button", { name: "Enregistrer mes suivis" }).click();
  await expect(zone.getByRole("status")).toHaveText("Suivis enregistrés.");
  await page.reload();
  await expect(champ).toHaveValue("12,5");

  await page.goto("/bilan");
  const bilan = page.getByRole("region", { name: "Mes suivis" });
  await expect(bilan.getByRole("img", { name: new RegExp(`^${nom} sur 7 jours : dernier 12,5 pages`) })).toBeVisible();

  await page.goto("/journal");
  await zone.getByRole("button", { name: `Arrêter le suivi ${nom}` }).click();
  await expect(champ).toHaveCount(0);
  const lus = await (await page.request.get("/api/jarvis/suivis", { headers: { Origin: baseURL! } })).json();
  expect(lus.suivis.map((s: { nom: string }) => s.nom)).not.toContain(nom);
});

import AxeBuilder from "@axe-core/playwright";

import { expect, preparerApprentissage, test } from "./outils";

/** Page « Ce que Jarvis sait » : un fait ajouté et corrigé, une méthode acceptée, une règle changée. */
test("ce que Jarvis sait : fait, méthode et règle", async ({ page }, info) => {
  const nom = info.project.name; // la base est partagée entre les appareils
  const methode = `Rythme ${nom}`;
  preparerApprentissage(methode, `Suite ${nom}`);
  await page.goto("/memoire");
  await expect(page.getByRole("heading", { level: 1, name: "Ce que Jarvis sait" })).toBeVisible();

  const faits = page.getByRole("region", { name: "Sur toi" });
  const fait = `Je préfère les réponses courtes (${nom})`;
  await faits.getByLabel("Ajouter un fait").fill(fait);
  await faits.getByRole("button", { name: "Ajouter", exact: true }).click();
  await expect(faits.getByRole("listitem").filter({ hasText: fait })).toBeVisible();
  await faits.getByRole("button", { name: `Corriger ${fait}` }).click();
  const corrige = fait.replace("courtes", "détaillées");
  await faits.locator("textarea").fill(corrige);
  await faits.getByRole("button", { name: "Enregistrer" }).click();
  await expect(faits.getByRole("listitem").filter({ hasText: corrige })).toBeVisible();

  const m = page.getByRole("region", { name: "Méthodes apprises" }).getByRole("listitem").filter({ hasText: methode });
  await expect(m).toContainText("(à valider)");
  await m.getByRole("button", { name: `Corriger ${methode}` }).click();
  await m.getByLabel("Ce que Jarvis doit faire").fill("Compte 50 minutes.");
  await m.getByRole("button", { name: "Enregistrer" }).click();
  await expect(m).toContainText("Compte 50 minutes.");
  await m.getByRole("button", { name: `Retenir ${methode}` }).click();
  await expect(m).not.toContainText("(à valider)");

  const regle = page.getByLabel("Relance si le sommeil manque depuis");
  await regle.fill("99");
  await regle.press("Enter");
  await expect(page.getByRole("alert").filter({ hasText: "de 1 à 30" })).toBeVisible();
  await expect(regle).toHaveValue("3");
  await regle.fill("5");
  await regle.press("Enter");
  await expect(page.getByRole("status").filter({ hasText: "Règle changée" })).toBeVisible();
  const ligne = page.getByRole("listitem").filter({ has: regle });
  await expect(ligne).toContainText("(au départ : 3)");
  await page.getByText(/règles fixes de Jarvis/).click();
  const regles = page.getByRole("list", { name: "Règles de Jarvis" });
  await expect(regles).toContainText("Un créneau à heure fixe est un rendez-vous");
  await expect(regles.getByRole("listitem")).toHaveCount(11);

  const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(violations.map((v) => `${v.id} ${v.nodes[0].target}`)).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
  if (process.env.CAPTURES) await page.screenshot({ path: `${process.env.CAPTURES}/memoire-${nom}.png`, fullPage: true });

  // Remis comme avant pour les autres appareils
  await regle.fill("3");
  await regle.press("Enter");
  await expect(ligne).not.toContainText("(au départ : 3)");
  for (const [zone, titre] of [[faits.getByRole("listitem").filter({ hasText: corrige }), corrige], [m, methode]] as const) {
    await zone.getByRole("button", { name: `Supprimer ${titre}` }).click();
    await zone.getByRole("button", { name: `Confirmer : supprimer ${titre}` }).click();
    await expect(zone).toHaveCount(0);
  }
});

import AxeBuilder from "@axe-core/playwright";

import { expect, preparerApprentissage, test } from "./outils";

/** Page Automatisations : une routine de bout en bout, une méthode acceptée, une demande copiée. */
test("automatisations : routine, méthode apprise et demande", async ({ page }, info) => {
  const suffixe = info.project.name; // la base est partagée entre les appareils
  const [routine, methode, demande] = [`Bouger ${suffixe}`, `Durée ${suffixe}`, `Export ${suffixe}`];
  preparerApprentissage(methode, demande);
  await page.goto("/automatisations");

  // Routine : créée, essayée, mise en pause, supprimée.
  const routines = page.getByRole("region", { name: "Routines" });
  await routines.getByRole("button", { name: "Nouvelle routine" }).click();
  await routines.getByLabel("Nom de la routine").fill(routine);
  await routines.getByLabel("Texte").fill("Bouger un peu");
  await routines.getByLabel("Quels jours").selectOption("dimanche");
  await routines.getByLabel("Condition").selectOption("pas_de_sport");
  await routines.getByRole("button", { name: "Créer la routine" }).click();
  await expect(page.getByRole("status").filter({ hasText: "créée" })).toBeVisible();
  const carte = routines.getByRole("listitem").filter({ hasText: routine });
  await expect(carte).toContainText(/chaque dimanche à 18:00, si aucune séance de sport n'est notée/i);
  await carte.getByRole("button", { name: `Essayer ${routine}` }).click();
  await expect(carte).toContainText("Rappel envoyé : Bouger un peu");
  await carte.getByRole("button", { name: `Mettre en pause ${routine}` }).click();
  await expect(carte).toContainText("(en pause)");

  // Méthode : corrigée puis retenue.
  const methodes = page.getByRole("region", { name: "Méthodes apprises" });
  const m = methodes.getByRole("listitem").filter({ hasText: methode });
  await expect(m).toContainText("(à valider)");
  await m.getByRole("button", { name: `Corriger ${methode}` }).click();
  await m.getByLabel("Ce que Jarvis doit faire").fill("Compte 50 minutes.");
  await m.getByRole("button", { name: "Enregistrer" }).click();
  await expect(m).toContainText("Compte 50 minutes.");
  await m.getByRole("button", { name: `Retenir ${methode}` }).click();
  await expect(m).not.toContainText("(à valider)");

  // Demande : texte prêt pour Claude Code, puis faite.
  const demandes = page.getByRole("region", { name: "Demandes pour Claude Code" });
  const d = demandes.getByRole("listitem").filter({ hasText: demande });
  await d.getByText("Voir le texte pour Claude Code").click();
  await expect(d).toContainText(`Ajoute ceci à Jarvis : ${demande}`);

  // Page remplie, formulaire ouvert : accessible, rien ne déborde.
  await routines.getByRole("button", { name: "Nouvelle routine" }).click();
  const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(violations.map((v) => `${v.id} ${v.nodes[0].target}`)).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);

  await d.getByRole("button", { name: `Marquer faite ${demande}` }).click();
  await expect(d).toContainText("faite");
  for (const [zone, nom] of [[carte, routine], [m, methode], [d, demande]] as const) {
    await zone.getByRole("button", { name: `Supprimer ${nom}` }).click();
    await zone.getByRole("button", { name: `Confirmer : supprimer ${nom}` }).click();
    await expect(zone).toHaveCount(0);
  }
});

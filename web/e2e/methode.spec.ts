import { expect, test } from "./outils";

/** Méthode de la semaine : mode et priorités (page Revue), Pilotest (Pilote), revue du dimanche. */

test("mode, priorités, Pilotest et revue du dimanche", async ({ page }) => {
  // « Cette semaine » est sur la page Revue, plus sur Objectifs
  await page.goto("/objectifs");
  await expect(page.getByRole("region", { name: /Cette semaine/ })).toHaveCount(0);
  await page.goto("/revue");
  const semaine = page.getByRole("region", { name: /Cette semaine/ });
  await semaine.getByRole("radio", { name: "Plan B" }).click();
  await expect(semaine.getByRole("heading", { name: /Plan B/ })).toBeVisible();
  const p1 = semaine.getByRole("textbox", { name: "Priorité 1" });
  const texte = `Finir le rendu ${Date.now()}`; // unique : la base est partagée entre projets
  await p1.fill(texte);
  const enregistre = page.waitForResponse((r) => r.url().includes("/api/jarvis/semaine/") && r.request().method() === "PUT");
  await p1.blur();
  await enregistre;
  await page.reload();
  const rechargee = page.getByRole("region", { name: /Cette semaine/ });
  await expect(rechargee.getByRole("textbox", { name: "Priorité 1" })).toHaveValue(texte);
  await expect(rechargee.getByRole("radio", { name: "Plan B" })).toHaveAttribute("aria-checked", "true");

  await page.goto("/pilote");
  const pilotest = page.getByRole("region", { name: "Sessions Pilotest" });
  await pilotest.getByLabel("Durée (min)").fill("30");
  await pilotest.getByLabel("Score (/100)").fill("72");
  await pilotest.getByRole("button", { name: "Ajouter" }).click();
  await expect(pilotest.getByRole("list", { name: "Dernières sessions Pilotest" })).toContainText("72");

  await page.goto("/revue");
  await expect(page.getByRole("heading", { name: /1\. Bilan de la semaine/ })).toBeVisible();
  await page.getByRole("button", { name: "Suivant" }).click();
  await page.getByRole("region", { name: /Météo de la semaine/ }).getByRole("radio", { name: "Dégradé" }).click();
  await expect(page.getByText("Examens ou grosse crise au travail").first()).toBeVisible();
  await page.getByRole("button", { name: "Suivant" }).click();
  await expect(page.getByRole("heading", { name: /3\. Les 3 priorités/ })).toBeVisible();
  while (await page.getByRole("button", { name: "Suivant" }).isVisible()) await page.getByRole("button", { name: "Suivant" }).click();
  // Base partagée entre appareils : la revue peut déjà être enregistrée par un autre projet.
  await page.getByRole("button", { name: /Terminer la revue|Revue enregistrée/ }).click();
  await expect(page.getByRole("button", { name: "Revue enregistrée ✓" })).toBeVisible();
});

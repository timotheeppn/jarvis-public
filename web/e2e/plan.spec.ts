import { expect, test } from "./outils";

const demain = () => new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Paris" }).format(new Date(Date.now() + 86_400_000));

/** Planificateur : une tâche ouverte est placée dans la journée de demain (quelle que soit l'heure
 * du test), depuis la page Objectifs (vieux lien /agenda compris). Le retrait d'une session est couvert par les tests de l'API. */
test("planifier sa journée", async ({ page }, info) => {
  const titre = `réviser le plan ${info.project.name} ~1h`;
  await page.goto("/objectifs");
  await page.getByLabel("Nouvelle tâche", { exact: true }).fill(titre);
  await page.getByRole("button", { name: "Ajouter la tâche" }).click();
  await expect(page.getByRole("checkbox", { name: /réviser le plan/ }).first()).toBeVisible();

  await page.goto(`/agenda?date=${demain()}`);
  await expect(page).toHaveURL(/\/objectifs\?/);
  await expect(page.getByRole("button", { name: "Mois", exact: true })).toHaveAttribute("aria-pressed", "true");
  const plan = page.getByRole("region", { name: "Plan du jour" });
  await plan.getByRole("button", { name: /Planifier ma journée|Refaire le plan/ }).click();
  await plan.getByText(/^Voir (les|la) /).click();
  await expect(plan.getByRole("list", { name: "Sessions de travail" }).getByText(/réviser le plan/).first()).toBeVisible();
  // La session apparaît aussi dans la semaine, qui s'ouvre sur ce jour-là
  await page.getByRole("button", { name: "Semaine", exact: true }).click();
  await expect(page.getByRole("region", { name: "Semaine", exact: true }).getByText(/réviser le plan/).first()).toBeVisible();
});

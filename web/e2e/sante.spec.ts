import { expect, preparerSante, test } from "./outils";

/** Données de l'app Santé (inventées) : dernières valeurs, courbe par mois et moyennes par an. */
test("santé : mesures importées, par mois et par an", async ({ page }) => {
  preparerSante();
  await page.goto("/sport");
  const zone = page.getByRole("region", { name: "App Santé" });
  await expect(zone.getByRole("img", { name: /^Pas, par mois sur \d+ mois/ })).toBeVisible();
  const vo2 = zone.getByRole("button", { name: /^VO2 max/ });
  await vo2.click();
  await expect(vo2).toHaveAttribute("aria-pressed", "true");
  await expect(zone.getByRole("table", { name: "VO2 max, par an" }).getByRole("row", { name: /^2030/ })).toContainText("40 mL/kg/min");
  await expect(zone.getByRole("img", { name: /^VO2 max, par mois/ })).toBeVisible();
});

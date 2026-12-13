import { expect, test } from "./outils";

/** Résumé de la semaine (page Bilan) : vide au départ, navigation de semaine en semaine. Claude est
 * coupé dans l'e2e (JARVIS_IA=0) : le bouton est désactivé et le dit. */
test("résumé de la semaine : navigation et Claude coupé", async ({ page }) => {
  await page.goto("/bilan");
  const bloc = page.getByRole("region", { name: "Résumé de la semaine" });
  await expect(bloc.getByText("Pas encore de résumé pour cette semaine.")).toBeVisible();
  await expect(bloc.getByRole("button", { name: "Écrire le résumé" })).toBeDisabled();
  await expect(bloc.getByText("Claude est coupé")).toBeVisible();
  const semaine = bloc.getByRole("navigation", { name: "Choisir la semaine" });
  const avant = await semaine.textContent();
  await semaine.getByRole("button", { name: "Semaine précédente" }).click();
  await expect(semaine).not.toHaveText(avant ?? "");
});

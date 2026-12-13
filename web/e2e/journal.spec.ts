import { expect, test } from "./outils";

/** Journal : ce qui est enregistré apparaît dans « Déjà rempli » avec un aperçu et une coche
 * verte ; « Pas de sport aujourd'hui » se coche et compte comme rempli. Un jour par appareil. */
test("journal : aperçu du déjà rempli et jour sans sport", async ({ page }, info) => {
  const jour = info.project.name === "iphone" ? "2020-02-04" : "2020-02-03";
  await page.goto(`/journal?date=${jour}`);
  await expect(page.getByRole("region", { name: "Déjà rempli" })).toHaveCount(0);

  await page.getByLabel("Ce que j'ai rédigé").fill("Rapport de TP4 sur la couverture de tests");
  await page.getByLabel("Pas de sport aujourd'hui (repos)").check();
  await page.getByRole("button", { name: "Enregistrer ma journée" }).click();
  await expect(page.getByText("Journée enregistrée.")).toBeVisible();

  const deja = page.getByRole("region", { name: "Déjà rempli" });
  await expect(deja.getByText("Rapport de TP4 sur la couverture de tests")).toBeVisible();
  await expect(deja.getByText("pas de sport (repos)")).toBeVisible();
  await expect(page.getByRole("group", { name: /Travail/ }).getByRole("img", { name: "déjà rempli" })).toBeVisible();
  await expect(page.getByRole("group", { name: /Sport et kiné/ }).getByRole("img", { name: "déjà rempli" })).toBeVisible();

  // Rechargé : la case reste cochée.
  await page.reload();
  await expect(page.getByLabel("Pas de sport aujourd'hui (repos)")).toBeChecked();
});

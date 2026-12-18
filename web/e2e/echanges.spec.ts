import { expect, preparerPochette, test } from "./outils";

// Pochettes (vue de la Base de connaissance) : une pochette rassemblée par Jarvis montre ses fichiers (ouvrir la fiche,
// télécharger), et se supprime après confirmation sans toucher aux fichiers.
test("pochettes : l'ancienne adresse y mène, ouvrir, télécharger et supprimer", async ({ page }) => {
  preparerPochette("Pochette e2e");
  await page.goto("/echanges"); // ancienne adresse
  await expect(page).toHaveURL(/\/cours\?vue=pochettes$/);
  await expect(page.getByRole("heading", { level: 1, name: "Base de connaissance" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Pochettes" })).toHaveAttribute("aria-current", "page");
  const pochette = page.locator("details", { hasText: "Pochette e2e" });
  await expect(pochette).toHaveAttribute("open", ""); // la plus récente est ouverte
  await expect(pochette.getByText(/2 fichiers/)).toBeVisible();
  const telecharger = pochette.getByRole("link", { name: "Télécharger td1-unity.md" });
  await expect(telecharger).toHaveAttribute("href", /\/api\/jarvis\/savoirs\/fichiers\/\d+\/contenu\?telecharger=1$/);
  const reponse = await page.request.get((await telecharger.getAttribute("href"))!);
  expect(reponse.status()).toBe(200);

  await pochette.getByRole("button", { name: "Supprimer" }).click();
  await pochette.getByRole("button", { name: "Oui, supprimer la pochette" }).click();
  await expect(page.locator("details", { hasText: "Pochette e2e" })).toHaveCount(0);
  await page.reload();
  await expect(page.locator("details", { hasText: "Pochette e2e" })).toHaveCount(0);

  await page.goto("/cours?fichier=1");
  await expect(page.getByRole("heading", { level: 2 }).first()).toBeVisible(); // le fichier est toujours là
});

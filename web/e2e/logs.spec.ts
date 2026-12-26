import { expect, test } from "@playwright/test";

// Journal des logs : une erreur de l'API et une erreur JavaScript du navigateur y arrivent,
// et l'onglet Logs de Système les montre, filtrées par niveau.
test("logs : erreurs de l'API et du navigateur visibles, filtre, copier", async ({ page }, info) => {
  const id = info.project.name === "iphone" ? 999998 : 999999;
  await page.goto("/");
  await page.getByRole("heading", { level: 1 }).first().waitFor();
  const origine = new URL(page.url()).origin;
  const r = await page.request.delete(`/api/jarvis/taches/${id}`, { headers: { Origin: origine } });
  expect(r.status()).toBe(404);

  await page.evaluate((nom) => setTimeout(() => { throw new Error(`erreur e2e ${nom}`); }), info.project.name);
  await page.waitForTimeout(500); // laisse partir l'envoi au journal

  await page.goto("/logs");
  await expect(page.getByRole("heading", { level: 1, name: "Système" })).toBeVisible();
  const lignes = page.getByRole("list", { name: "Lignes du journal" });
  await expect(lignes).toContainText(`DELETE /api/v1/taches/${id} → 404`);
  await expect(lignes).toContainText(`erreur e2e ${info.project.name}`);
  await expect(lignes).toContainText("API démarrée (base en version");

  await page.getByRole("radio", { name: "Erreurs" }).click();
  await expect(lignes).toContainText(`erreur e2e ${info.project.name}`);
  await expect(lignes).not.toContainText(`DELETE /api/v1/taches/${id}`);
  await page.getByRole("radio", { name: "Avertissements" }).click();
  await expect(lignes).toContainText(`DELETE /api/v1/taches/${id} → 404`);
  await page.getByRole("button", { name: "Rafraîchir", exact: true }).click();
  await expect(lignes).toContainText(`DELETE /api/v1/taches/${id} → 404`);

  await page.context().grantPermissions(["clipboard-read", "clipboard-write"]).catch(() => {});
  await page.getByRole("button", { name: "Copier", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: /copiée|Copie impossible/ })).toBeVisible();
});

test("Système mène aux logs", async ({ page }) => {
  await page.goto("/systeme");
  await page.getByRole("navigation", { name: "Système" }).getByRole("link", { name: "Logs" }).click();
  await expect(page.getByRole("list", { name: "Lignes du journal" })).toBeVisible();
});

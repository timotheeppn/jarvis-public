import { expect, test } from "./outils";

// Système montre ce qui tourne sur le PC (services, ports, programmes) ; Logs donne les commandes
// à copier depuis l'ordinateur de développement.
test("système : services, ports et programmes du PC", async ({ page }) => {
  await page.goto("/systeme");
  const machine = page.getByRole("region", { name: /Ce qui tourne sur le PC/ });
  await expect(machine.getByText("systemctl --user status jarvis claude-remote")).toBeVisible();
  await expect(machine.getByText("ss -ltnp")).toBeVisible();
  await machine.getByText("Programmes").click();
  await expect(machine.locator("pre").last()).toContainText("PID");
  await machine.getByRole("button", { name: "Rafraîchir" }).click();
  await expect(machine.getByText("ss -ltnp")).toBeVisible();
});

test("logs : commandes à copier pour lancer le Jarvis de dev", async ({ page }) => {
  await page.goto("/logs");
  const commandes = page.getByRole("list", { name: "Commandes à copier" });
  await expect(commandes).toContainText("scripts/dev.sh");
  await expect(commandes).toContainText("scripts/mettre-a-jour.sh");
  await expect(commandes.getByRole("button", { name: /^Copier Lancer le Jarvis de dev/ })).toBeVisible();
});

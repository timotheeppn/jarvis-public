import { allerParLeMenu, expect, montrerOnglets, test } from "./outils";

test("la page Aujourd'hui s'affiche avec la progression et les messages", async ({
  page,
}) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { level: 1, name: "Aujourd'hui" }),
  ).toBeVisible();
  // Sur téléphone, l'accueil s'ouvre sur la nébuleuse seule.
  const progression = page.getByRole("img", { name: /champs sur 5 remplis/ }).first();
  if (test.info().project.name === "iphone") await expect(progression).not.toBeInViewport();
  else await expect(progression).toBeVisible();
  await expect(
    page.getByRole("list", { name: "Messages de Jarvis" }),
  ).toBeHidden(); // discussion fermée
  await page.getByRole("button", { name: "Parler à Jarvis" }).click();
  await expect(
    page.getByRole("list", { name: "Messages de Jarvis" }).first(),
  ).toBeVisible();
});

test("le chat central répond et sait ouvrir une page", async ({ page }) => {
  await page.goto("/");
  const chat = page.getByRole("region", { name: "Discussion avec Jarvis" });
  await expect(chat).toBeHidden();
  await page.getByRole("button", { name: "Parler à Jarvis" }).click();
  await expect(chat).toBeVisible();
  await expect(page.getByLabel("Ta question")).toBeFocused();
  await page.getByLabel("Ta question").fill("Où j'en suis ?");
  await page.getByRole("button", { name: "Envoyer" }).click();
  await expect(chat.getByText(/sans IA/)).toBeVisible();
  await page.getByLabel("Ta question").fill("ouvre sport");
  await page.getByRole("button", { name: "Envoyer" }).click();
  await expect(
    page.getByRole("heading", { level: 1, name: "Santé" }),
  ).toBeVisible();
});

test("fenêtre basse et cartes pleines : la discussion de l'accueil reste dans l'écran", async ({ page }) => {
  test.skip(test.info().project.name !== "ordinateur", "accueil en trois colonnes seulement");
  await page.setViewportSize({ width: 1280, height: 720 });
  await page.goto("/");
  // Une carte plus haute que son tiers de colonne, comme avec beaucoup de cours et de tâches.
  await page.addStyleTag({ content: ".hud-cote > * > :first-child { min-height: 300px }" });
  await page.getByRole("button", { name: "Parler à Jarvis" }).click();
  await expect(page.getByRole("button", { name: "Envoyer" })).toBeInViewport({ ratio: 1 });
});

test("Ctrl+K ouvre la palette et Échap la ferme", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("heading", { level: 1, name: "Aujourd'hui" }).waitFor();
  await page.keyboard.press("Control+k");
  const palette = page.getByRole("dialog", { name: "Menu" });
  await expect(palette).toBeVisible();
  await expect(
    page.getByRole("combobox", { name: "Aller à la page" }),
  ).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(palette).toBeHidden();
});

test("la palette mène aux pages à venir, et on revient à Aujourd'hui", async ({
  page,
}) => {
  await page.goto("/");
  await allerParLeMenu(page, "spo", "Santé");
  await expect(
    page.getByRole("heading", { level: 1, name: "Santé" }),
  ).toBeVisible();
  await page.getByRole("link", { name: /^Retour au menu/ }).click();
  await expect(
    page.getByRole("heading", { level: 1, name: test.info().project.name === "iphone" ? "Menu" : "Aujourd'hui" }),
  ).toBeVisible();
});

test("le bouton Menu ramène à l'accueil, pas à la page précédente", async ({
  page,
}) => {
  await page.goto("/");
  for (const [recherche, titre] of [
    ["spo", "Santé"],
    ["obj", "Objectifs"],
  ]) {
    await allerParLeMenu(page, recherche, titre);
    await expect(
      page.getByRole("heading", { level: 1, name: titre }),
    ).toBeVisible();
  }
  await page.getByRole("link", { name: /^Retour au menu/ }).click();
  // Téléphone : la page a été ouverte depuis le menu en cartes, on y retourne.
  const telephone = test.info().project.name === "iphone";
  await expect(
    page.getByRole("heading", { level: 1, name: telephone ? "Menu" : "Aujourd'hui" }),
  ).toBeVisible();
  await expect(page).toHaveURL(telephone ? /\/menu$/ : /\/$/);
});

test("une carte de colonne mène à sa page", async ({ page }) => {
  await page.goto("/");
  await montrerOnglets(page);
  await page.getByRole("link", { name: /^Concentration :/ }).click();
  await expect(
    page.getByRole("heading", { level: 1, name: "Concentration" }),
  ).toBeVisible();
});

test("thème : lavande clair par défaut, passer en sauge depuis Ctrl+K, garder le choix, revenir à l'ambre depuis Personnalisation", async ({
  page,
}) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/");
  await page.getByRole("heading", { level: 1, name: "Aujourd'hui" }).waitFor();
  // Sans choix gardé : blanc et bleu lavande, même sur un appareil en sombre.
  await expect(page.locator("html")).toHaveAttribute("data-theme", "lavande");
  await expect(page.locator("html")).toHaveAttribute("data-mode", "clair");
  await page.keyboard.press("Control+k");
  await page
    .getByRole("combobox", { name: "Aller à la page" })
    .fill("theme sauge");
  await page.keyboard.press("Enter");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "sauge");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "sauge");
  await page.goto("/personnalisation");
  await page.getByRole("radio", { name: "Obsidienne et ambre" }).check();
  await expect(page.locator("html")).not.toHaveAttribute("data-theme", "sauge");
  await expect(page.locator("html")).not.toHaveAttribute("data-theme", "lavande");
  // Mode clair ou sombre, indépendant des couleurs, gardé après rechargement
  await page.getByRole("radio", { name: "Clair" }).check();
  await expect(page.locator("html")).toHaveAttribute("data-mode", "clair");
  await page.getByRole("radio", { name: "Graphite et lavande" }).check();
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-mode", "clair");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "lavande");
  await page.keyboard.press("Control+k");
  await page.getByRole("combobox", { name: "Aller à la page" }).fill("theme sombre");
  await page.keyboard.press("Enter");
  await expect(page.locator("html")).toHaveAttribute("data-mode", "sombre");
});

test("menu ouvert : la page derrière ne défile plus, et revient où elle était", async ({ page, isMobile }) => {
  await page.goto("/journal");
  await page.evaluate(() => window.scrollTo(0, 200));
  const avant = await page.evaluate(() => window.scrollY);
  await page.keyboard.press("Control+k");
  const menu = page.getByRole("dialog", { name: "Menu" });
  await expect(menu).toBeVisible();
  expect(await page.evaluate(() => getComputedStyle(document.documentElement).overflow)).toBe("hidden");
  if (!isMobile) {
    // Molette sur le fond, hors du menu (pas de molette sur un téléphone émulé)
    await page.mouse.move(10, 10);
    await page.mouse.wheel(0, 600);
    await page.waitForTimeout(300);
  }
  expect(await page.evaluate(() => window.scrollY)).toBe(avant);
  await page.keyboard.press("Escape");
  await expect(menu).toBeHidden();
  expect(await page.evaluate(() => window.scrollY)).toBe(avant);
});

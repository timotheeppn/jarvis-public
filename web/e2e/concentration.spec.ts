import { expect, test } from "./outils";

test("lancer puis arrêter le chrono enregistre une session", async ({
  page,
}) => {
  await page.goto("/concentration");
  await page.getByRole("radio", { name: "Chrono" }).click();
  const sessions = page
    .getByRole("list", { name: "Sessions de ce jour" })
    .getByRole("listitem");
  const avant = await sessions.count();
  await page.getByRole("button", { name: "Commencer" }).click();
  await expect(page.getByRole("button", { name: "Arrêter" })).toBeVisible();
  await expect(page.getByRole("timer")).not.toHaveAttribute(
    "aria-label",
    "Temps écoulé : 00:00",
  );
  await page.reload(); // le chrono survit au rechargement
  await expect(page.getByRole("button", { name: "Arrêter" })).toBeVisible();
  await page.getByRole("button", { name: "Arrêter" }).click();
  await expect(page.getByRole("button", { name: "Commencer" })).toBeVisible();
  await expect(sessions).toHaveCount(avant + 1);
  await expect(page.getByTestId("total-concentration")).toBeVisible();
});

test("concentration notée après coup pour un jour passé, avec la courbe", async ({
  page,
}) => {
  await page.goto("/concentration");
  await expect(
    page.getByRole("img", { name: /^Concentration par jour sur 30 jours/ }),
  ).toBeVisible();
  const jour = page.getByLabel("Jour", { exact: true });
  const aujourdhui = (await jour.getAttribute("max"))!;
  const veille = new Date(`${aujourdhui}T00:00:00Z`);
  veille.setUTCDate(veille.getUTCDate() - 1);
  await jour.fill(veille.toISOString().slice(0, 10));
  await page.getByLabel("Minutes", { exact: true }).fill("30");
  await page.getByRole("button", { name: /^Ajouter au / }).click();
  // Pas forcément la dernière : la séance hors ligne d'un autre test peut finir la veille au soir
  // quand la suite tourne la nuit.
  await expect(
    page.getByRole("list", { name: "Sessions de ce jour" }).getByRole("listitem").filter({ hasText: /23:\d\d → 23:59/ }).first(),
  ).toBeVisible();
});

test("minuteur Perso 1/1 : le temps restant diminue, puis la pause commence", async ({
  page,
}) => {
  await page.clock.install();
  await page.goto("/concentration");
  await page.getByRole("radio", { name: "Minuteur" }).click();
  await expect(page.getByRole("radio", { name: "Minuteur" })).toHaveAttribute(
    "aria-checked",
    "true",
  );
  await page.getByRole("radiogroup", { name: "Durée" }).getByRole("radio", { name: "Perso" }).click();
  await page.getByLabel("Travail (min)").fill("0");
  await expect(
    page.getByRole("alert").filter({ hasText: "entre 1 et 180" }),
  ).toBeVisible();
  await page.getByLabel("Travail (min)").fill("1");
  await page.getByLabel("Pause (min)").fill("1");
  await page.getByRole("button", { name: "Commencer" }).click();
  const minuteur = page.getByRole("timer");
  await expect(minuteur).toHaveAttribute("aria-label", "Temps restant : 01:00");
  await expect(page.getByText("Travail", { exact: true })).toBeVisible();
  await page.clock.runFor(3000);
  await expect(minuteur).toHaveAttribute(
    "aria-label",
    /Temps restant : 00:5\d/,
  );
  await expect(page).toHaveTitle(/00:5\d · Travail — Jarvis/);
  await page.getByRole("button", { name: "Pause", exact: true }).click();
  await expect(page.getByRole("button", { name: "Reprendre" })).toBeVisible();
  await page.getByRole("button", { name: "Arrêter" }).click();
  await expect(page.getByRole("button", { name: "Commencer" })).toBeVisible();
});

test("concentration : barres domaine et durée, bruit blanc, plein écran", async ({ page }) => {
  await page.goto("/concentration");
  await page.getByRole("radio", { name: "Minuteur" }).click();
  const domaines = page.getByRole("radiogroup", { name: "Domaine" });
  await domaines.getByRole("radio", { name: "Pilote" }).click();
  await expect(domaines.getByRole("radio", { name: "Pilote" })).toHaveAttribute("aria-checked", "true");
  const durees = page.getByRole("radiogroup", { name: "Durée" });
  await durees.getByRole("radio", { name: /^50 min/ }).click();
  await expect(page.getByRole("timer")).toHaveAttribute("aria-label", "Temps restant : 50:00");
  // Le chrono n'a pas de barre de durée.
  await page.getByRole("radio", { name: "Chrono" }).click();
  await expect(durees).toHaveCount(0);
  await page.getByRole("radio", { name: "Minuteur" }).click();

  const bruit = page.getByRole("button", { name: /Bruit blanc/ });
  await bruit.click();
  await expect(bruit).toHaveAttribute("aria-pressed", "true");
  await bruit.click();
  await expect(bruit).toHaveAttribute("aria-pressed", "false");

  await page.getByRole("button", { name: "Plein écran" }).click();
  const plein = page.getByRole("dialog", { name: "Minuteur en plein écran" });
  await expect(plein).toBeVisible();
  await expect(plein).toContainText("50");
  await plein.getByRole("button", { name: "Quitter le plein écran" }).click();
  await expect(plein).toHaveCount(0);
});

test("chrono : pause et reprise suivies par un second appareil", async ({ page, browser, baseURL }) => {
  await page.goto("/concentration");
  await page.getByRole("radio", { name: "Chrono" }).click();
  const contexte = await browser.newContext({ ...test.info().project.use, baseURL });
  const autre = await contexte.newPage(); // ouvert avant : il doit suivre sans être rechargé
  await autre.goto("/concentration");

  await page.getByRole("button", { name: "Commencer" }).click();
  await expect(page.getByRole("button", { name: "Arrêter" })).toBeVisible(); // séance ouverte sur le serveur : l'autre peut la lire
  await autre.evaluate(() => document.dispatchEvent(new Event("visibilitychange"))); // sans attendre la relecture au repos
  await expect(autre.getByRole("button", { name: "Arrêter" })).toBeVisible();
  await expect(page.getByRole("timer")).not.toHaveAttribute("aria-label", "Temps écoulé : 00:00");
  await page.getByRole("button", { name: "Pause", exact: true }).click();
  await expect(page.getByRole("button", { name: "Reprendre" })).toBeVisible();
  const fige = (await page.getByRole("timer").getAttribute("aria-label"))!;
  expect(fige).not.toBe("Temps écoulé : 00:00"); // la pause garde le compteur
  await expect(autre.getByRole("button", { name: "Reprendre" })).toBeVisible({ timeout: 10_000 });
  await expect(autre.getByRole("timer")).toHaveAttribute("aria-label", fige);

  await autre.getByRole("button", { name: "Reprendre" }).click(); // et dans l'autre sens
  await expect(page.getByRole("button", { name: "Pause", exact: true })).toBeVisible({ timeout: 10_000 });
  await page.getByRole("button", { name: "Arrêter" }).click();
  await expect(page.getByRole("button", { name: "Commencer" })).toBeVisible();
  await contexte.close();
});

test("plein écran : rien n'est coupé au-delà d'une heure", async ({ page }) => {
  // Sans le vrai plein écran du navigateur (absent sur iPhone) : une fenêtre agrandie ne se redimensionne pas.
  await page.addInitScript(() => Object.defineProperty(Element.prototype, "requestFullscreen", { value: undefined }));
  let ecoule = 0;
  // Chrono factice en cours depuis `ecoule` secondes, servi à la place du vrai état.
  await page.route("**/api/jarvis/minuteur", async (route) => {
    const r = await (await route.fetch()).json();
    r.concentration.active = { id: 1, date: r.concentration.date, debut: `${r.concentration.date}T00:00:00`, heure_debut: "00:00", heure_fin: null, duree_min: null, domaine: "ecole", objectif_id: null, ecoule_s: ecoule };
    await route.fulfill({ json: r });
  });
  await page.goto("/concentration");
  await page.getByRole("radio", { name: "Chrono" }).click();
  const chiffres = page.getByRole("dialog", { name: "Minuteur en plein écran" }).locator(".chiffres");
  const { width, height } = page.viewportSize()!;
  await page.getByRole("button", { name: "Plein écran" }).click();
  for (const [secondes, debut] of [[3900, "1:05"], [36300, "10:05"]] as const) {
    ecoule = secondes;
    await page.evaluate(() => document.dispatchEvent(new Event("visibilitychange"))); // relit l'état
    await expect(chiffres).toContainText(debut);
    for (const taille of [{ width, height }, { width: height, height: width }]) {
      await page.setViewportSize(taille);
      for (const bout of await chiffres.locator("span").all()) {
        const b = (await bout.boundingBox())!;
        expect(b.x).toBeGreaterThanOrEqual(0);
        expect(b.x + b.width).toBeLessThanOrEqual(taille.width);
      }
    }
  }
});

test("concentration : du temps ajouté à la main depuis la page", async ({ page }) => {
  await page.goto("/concentration");
  await page.getByRole("button", { name: "Ajouter du temps" }).click();
  await page.getByLabel("Minutes de concentration").fill("25");
  const envoi = page.waitForResponse((r) => r.url().endsWith("/concentration/ajouter"));
  await page.getByRole("button", { name: "Ajouter", exact: true }).click();
  expect((await envoi).ok()).toBeTruthy();
  await expect(page.getByRole("button", { name: "Ajouter du temps" })).toBeVisible();
});

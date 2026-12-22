import { expect, test } from "./outils";

// Jour de Jarvis (fuseau de Paris), pas celui de la machine : en CI (UTC), entre minuit et 1 h, ce n'est pas le même.
const iso = (d: Date) => new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Paris" }).format(d);

test.beforeEach(({}, info) => {
  test.skip(info.project.name !== "ordinateur", "la bande n'existe que sur le PC");
});

// ScreenPad de l'UX482 : 1536 × 412 avec le zoom de 125 % de GNOME, 1920 × 515 sans zoom.
for (const [width, height] of [
  [1536, 412],
  [1920, 515],
]) {
  test(`écran du ScreenPad : tout tient en ${width} × ${height}, une tâche se coche et se décoche`, async ({ page, request, baseURL }) => {
    const titre = `Écran ${width} ${Date.now()}`;
    const cree = await request.post("/api/jarvis/taches", {
      headers: { Origin: new URL(baseURL!).origin },
      data: { titre, date_echeance: iso(new Date()) },
    });
    expect(cree.status()).toBe(201);

    await page.setViewportSize({ width, height });
    await page.goto("/ecran");
    for (const nom of ["Concentration", "À faire", "Suivi", "Ma journée"]) {
      await expect(page.getByRole("region", { name: nom })).toBeVisible();
    }
    // La bande se lit d'un coup d'œil : pas de défilement, et rien ne sort de sa colonne.
    const deborde = await page.evaluate(() =>
      [".ecran", ".chrono-bande .reglages"].filter((s) => {
        const el = document.querySelector(s)!;
        return el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1;
      }),
    );
    expect(deborde).toEqual([]);

    const tache = page.getByRole("button", { name: `Cocher : ${titre}` });
    await tache.click();
    await expect(tache).toHaveCount(0);
    await page.getByRole("button", { name: "Annuler" }).click();
    await expect(tache).toBeVisible();
    await tache.click();
    await expect(tache).toHaveCount(0);
  });
}

test("écran du ScreenPad : Pomodoro, pause, et boutons dans la colonne", async ({ page }) => {
  await page.setViewportSize({ width: 1536, height: 412 });
  await page.goto("/ecran");
  const outil = page.getByRole("region", { name: "Concentration" });
  await outil.getByRole("radio", { name: "Minuteur" }).click();
  await outil.getByRole("button", { name: "Commencer" }).click();
  await expect(outil.getByRole("timer")).toHaveText(/^2[45]:\d\d$/);
  await outil.getByRole("button", { name: "Pause" }).click();
  await outil.getByRole("button", { name: "Reprendre" }).click();
  await outil.getByRole("button", { name: "Arrêter" }).click();
  await expect(outil.getByRole("button", { name: "Commencer" })).toBeVisible();

  // Pendant la pause, trois boutons côte à côte : état simulé, la vraie pause demande 25 min.
  await page.route("**/api/jarvis/minuteur", async (route) => {
    const r = await route.fetch();
    const corps = await r.json();
    corps.minuteur = { ...corps.minuteur, phase: "pause", reste_s: 200, duree_phase_s: 300, cycles: 1 };
    await route.fulfill({ response: r, json: corps });
  });
  await page.reload();
  await expect(outil.getByRole("button", { name: "Passer la pause" })).toBeVisible();
  const large = await page.evaluate(() => {
    const el = document.querySelector(".chrono-bande .reglages > :last-child")!;
    return el.scrollWidth - el.clientWidth;
  });
  expect(large).toBeLessThanOrEqual(1);
});

test("écran du ScreenPad : lavande clair, touche lune gardée, raccourcis vers le navigateur", async ({ page }) => {
  await page.setViewportSize({ width: 1536, height: 412 });
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/ecran");
  const html = page.locator("html");
  await expect(html).toHaveAttribute("data-theme", "lavande");
  await expect(html).toHaveAttribute("data-mode", "clair");
  await page.getByRole("button", { name: "Mode sombre" }).click();
  await expect(html).toHaveAttribute("data-mode", "sombre");
  await page.reload();
  await expect(html).toHaveAttribute("data-mode", "sombre");
  await expect(page.getByRole("button", { name: "Mode sombre" })).toHaveAttribute("aria-pressed", "true");
  for (const lien of await page.getByRole("navigation", { name: "Raccourcis" }).getByRole("link").all()) {
    await expect(lien).toHaveAttribute("target", "_blank");
  }
  // Le choix de la bande ne change pas les couleurs du reste de Jarvis.
  await page.goto("/concentration");
  await expect(html).not.toHaveAttribute("data-theme", "lavande");
});

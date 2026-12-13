import { expect, test } from "./outils";

const iso = (d: Date) => new Intl.DateTimeFormat("en-CA").format(d);

test("écran du ScreenPad : tout tient en 1920 × 515, une tâche se coche d'un toucher", async ({ page, request, baseURL }, info) => {
  test.skip(info.project.name !== "ordinateur", "la bande n'existe que sur le PC");
  const titre = `Écran ${info.project.name} ${Date.now()}`;
  const cree = await request.post("/api/jarvis/taches", {
    headers: { Origin: new URL(baseURL!).origin },
    data: { titre, date_echeance: iso(new Date()) },
  });
  expect(cree.status()).toBe(201);

  await page.setViewportSize({ width: 1920, height: 515 });
  await page.goto("/ecran");
  for (const nom of ["Maintenant", "Concentration", "Tâches du jour", /^Semaine · /, "Échéances"]) {
    await expect(page.getByRole("heading", { name: nom })).toBeVisible();
  }
  await expect(page.getByRole("navigation", { name: "Raccourcis" })).toBeVisible();
  // Pas de défilement : la bande se lit d'un coup d'œil.
  const deborde = await page.evaluate(() => {
    const el = document.querySelector("h1.sr-only")!.parentElement!;
    return el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1;
  });
  expect(deborde).toBe(false);

  await page.getByRole("button", { name: `Cocher : ${titre}` }).click();
  await expect(page.getByRole("button", { name: `Cocher : ${titre}` })).toHaveCount(0);
});

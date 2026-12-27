import { expect, test } from "./outils";

test("journal : la page restée ouverte n'efface pas ce qu'un autre appareil a écrit", async ({ page, baseURL }, info) => {
  const jour = info.project.name === "iphone" ? "2020-02-06" : "2020-02-05";
  await page.goto(`/journal?date=${jour}`);
  // Pendant ce temps, l'iPhone note le temps d'écran.
  const r = await page.request.put(`/api/jarvis/journal/${jour}`, { data: { ecran_min: 95 }, headers: { Origin: baseURL! } });
  expect(r.ok()).toBe(true);
  await page.getByLabel("Ce que j'ai rédigé").fill("Compte rendu");
  await page.getByRole("button", { name: "Enregistrer ma journée" }).click();
  await expect(page.getByText("Journée enregistrée.")).toBeVisible();
  const lu = await (await page.request.get(`/api/jarvis/aujourdhui?date=${jour}`)).json();
  expect(lu.journal.ecran_min).toBe(95);
  expect(lu.journal.travail_redige).toBe("Compte rendu");
});

test("dates impossibles dans l'adresse : la page du jour s'ouvre", async ({ page }) => {
  for (const chemin of ["/journal?date=2027-02-29", "/journal?date=2027-13-01", "/note?date=2027-02-30", "/objectifs?date=0000-00-00"]) {
    await page.goto(chemin);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page.getByText("L'API Python ne répond pas")).toHaveCount(0);
  }
});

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

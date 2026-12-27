import { expect, test } from "./outils";

// Jour fixe dans le passé : le chrono (qui écrit aujourd'hui) ne fausse pas la progression.
const JOUR_TEST = "/journal?date=2020-01-15";
const JOUR_TEST_2 = "/journal?date=2020-01-16"; // jour à part : ne fausse pas la progression du premier

test("remplir sa journée met à jour la progression", async ({ page }) => {
  await page.goto(JOUR_TEST);
  await page.getByLabel("Notions apprises").fill("Les graphes orientés");
  await page.getByRole("button", { name: "Ajouter une séance" }).click();
  await page.getByLabel("Catégorie de la séance 1").selectOption("Kiné");
  await page.getByLabel("Durée en minutes de la séance 1").fill("30");
  await page.getByRole("button", { name: "Enregistrer ma journée" }).click();
  await expect(page.getByRole("status")).toHaveText("Journée enregistrée.");
  await page.reload();
  await expect(page.getByLabel("Notions apprises")).toHaveValue(
    "Les graphes orientés",
  );
  await expect(page.getByLabel("Catégorie de la séance 1")).toHaveValue("Kiné");
  await expect(
    page.getByRole("img", { name: /^1 champs sur 5/ }),
  ).toBeVisible();
});

test("un nombre illisible est refusé sans effacer la valeur enregistrée", async ({
  page,
}) => {
  await page.goto(JOUR_TEST_2);
  await page.getByLabel("Concentration (min)").fill("45");
  await page.getByRole("button", { name: "Enregistrer ma journée" }).click();
  await expect(page.getByRole("status")).toHaveText("Journée enregistrée.");
  await page.getByLabel("Concentration (min)").fill("45min");
  await page.getByRole("button", { name: "Enregistrer ma journée" }).click();
  await expect(
    page.getByRole("form", { name: "Journal du jour" }).getByRole("alert"),
  ).toContainText("Concentration : nombre attendu");
  await page.reload();
  await expect(page.getByLabel("Concentration (min)")).toHaveValue("45");
});

test("on choisit un autre jour en touchant le titre, puis on revient à aujourd'hui", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByLabel("Choisir le jour").fill("2020-01-15");
  await expect(page).toHaveURL(/\?date=\d{4}-\d{2}-\d{2}$/);
  await expect(
    page.getByRole("heading", { level: 1, name: "Ma journée" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Revenir à aujourd'hui" }).click();
  await expect(
    page.getByRole("heading", { level: 1, name: "Aujourd'hui" }),
  ).toBeVisible();
});

test("le journal d'un autre jour s'ouvre avec Veille, vide", async ({
  page,
}) => {
  await page.goto("/journal");
  await page.getByRole("link", { name: "← Veille" }).click();
  await expect(page).toHaveURL(/\/journal\?date=\d{4}-\d{2}-\d{2}$/);
  await expect(
    page.getByRole("heading", { level: 1, name: "Journal de ce jour" }),
  ).toBeVisible();
  await expect(page.getByLabel("Notions apprises")).toHaveValue("");
  await page.getByRole("link", { name: "Revenir à aujourd'hui" }).click();
  await expect(
    page.getByRole("heading", { level: 1, name: "Remplir ma journée" }),
  ).toBeVisible();
});

test("la carte Remplir ma journée ouvre le journal, et on en revient", async ({
  page,
}) => {
  // Téléphone : la carte est dans le menu, et on y revient.
  const telephone = test.info().project.name === "iphone";
  const depart = telephone ? "Menu" : "Aujourd'hui";
  const carte = page.getByRole("link", { name: telephone ? /^Remplir ma journée/ : /^Remplir ma journée :/ });
  await page.goto(telephone ? "/menu" : "/");
  await carte.click();
  await expect(
    page.getByRole("heading", { level: 1, name: "Remplir ma journée" }),
  ).toBeVisible();
  await page.getByRole("link", { name: /^Retour au menu/ }).click();
  await expect(
    page.getByRole("heading", { level: 1, name: depart }),
  ).toBeVisible();
  await carte.click();
  await expect(
    page.getByRole("heading", { level: 1, name: "Remplir ma journée" }),
  ).toBeVisible();
  await page.locator("body").click({ position: { x: 5, y: 300 } });
  await page.keyboard.press("Control+z");
  await expect(
    page.getByRole("heading", { level: 1, name: depart }),
  ).toBeVisible();
});

test("système : base en bonne santé et sauvegarde à la demande", async ({
  page,
}) => {
  await page.goto("/systeme");
  await expect(
    page.getByRole("heading", { level: 1, name: "Système" }),
  ).toBeVisible();
  await expect(page.getByText("En bonne santé")).toBeVisible();
  await page.getByRole("button", { name: "Sauvegarder maintenant" }).click();
  await expect(
    page
      .getByRole("status")
      .filter({ hasText: "Sauvegarde créée et vérifiée" }),
  ).toBeVisible();
  await expect(
    page
      .getByRole("list", { name: "Sauvegardes existantes" })
      .getByRole("listitem")
      .first(),
  ).toBeVisible();
});

test("une heure invalide affiche une erreur compréhensible", async ({
  page,
}) => {
  await page.goto(JOUR_TEST);
  await page.getByLabel("Lever").fill("25h00");
  await page.getByRole("button", { name: "Enregistrer ma journée" }).click();
  await expect(
    page.getByRole("form", { name: "Journal du jour" }).getByRole("alert"),
  ).toContainText("Heure invalide");
});

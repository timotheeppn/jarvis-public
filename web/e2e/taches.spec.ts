import { expect, test } from "./outils";

// Les deux projets (ordinateur, iPhone) partagent la base de test : titres et jours propres à chacun.
// Jours comptés à Paris, comme le navigateur (timezoneId) et l'API : en CI, Node tourne en UTC et
// « demain » différerait entre minuit et 1 h (heure de Paris).
const iso = (d: Date) => new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Paris" }).format(d);
const dans = (jours: number) => iso(new Date(Date.now() + jours * 86_400_000));
const libelleJour = (date: string) =>
  new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" }).format(new Date(`${date}T00:00:00Z`));

test("tâches : date reconnue à la frappe, pas faite, reporter, cocher", async ({ page }, info) => {
  const nom = info.project.name;
  await page.goto("/objectifs");
  const champ = page.getByLabel("Nouvelle tâche", { exact: true });

  // « demain » est reconnu pendant la frappe, montré en badge, puis retiré du titre.
  await champ.fill(`appeler le garage ${nom} demain`);
  await expect(page.getByText("reconnue dans le texte")).toBeVisible();
  await expect(page.getByLabel("Échéance de la nouvelle tâche")).toHaveValue(dans(1));
  await page.getByRole("button", { name: "Ajouter la tâche" }).click();
  await expect(page.getByRole("region", { name: "Prochainement" }).getByRole("checkbox", { name: `appeler le garage ${nom}` })).toBeVisible();

  // Une date passée choisie dans le badge : une petite tâche va dans « Pas faites », sans alerte,
  // puis est reportée à aujourd'hui.
  const retard = `payer la cantine ${nom}`;
  await champ.fill(retard);
  await page.getByLabel("Échéance de la nouvelle tâche").fill(dans(-3));
  await page.getByRole("button", { name: "Ajouter la tâche" }).click();
  await page.getByText(/^Pas faites \(/).click();
  await expect(page.getByRole("list", { name: "En retard" }).getByRole("checkbox", { name: retard })).toHaveCount(0);
  await expect(page.getByRole("list", { name: "Pas faites" }).getByRole("checkbox", { name: retard })).toBeVisible();
  await page.getByRole("button", { name: `Reporter « ${retard} »` }).click();
  await page.getByRole("group", { name: `Nouvelle date pour « ${retard} »` }).getByRole("button", { name: "Aujourd'hui" }).click();
  const duJour = page.getByRole("list", { name: "Aujourd'hui" });
  await expect(duJour.getByRole("checkbox", { name: retard })).toBeVisible();

  // Cocher : la tâche part dans « Terminées », et le reste après rechargement.
  await duJour.getByRole("checkbox", { name: retard }).check();
  await expect(duJour.getByRole("checkbox", { name: retard })).toBeHidden(); // après un court retour visuel
  await page.getByText(/^Terminées \(/).click();
  await expect(page.getByRole("list", { name: "Terminées" }).getByRole("checkbox", { name: retard })).toBeChecked();
  await page.reload();
  await page.getByText(/^Terminées \(/).click();
  await expect(page.getByRole("list", { name: "Terminées" }).getByRole("checkbox", { name: retard })).toBeChecked();
});

test("tâches : ajouter une tâche sur un jour du calendrier", async ({ page }, info) => {
  const nom = info.project.name;
  const jour = dans(nom === "iphone" ? 4 : 3);
  await page.goto("/objectifs");
  await page.getByRole("button", { name: "Mois", exact: true }).click();
  const mois = page.getByRole("region", { name: "Agenda", exact: true });
  const calendrier = page.getByRole("group", { name: "Calendrier des tâches" });
  if (jour.slice(0, 7) !== dans(0).slice(0, 7)) await page.getByRole("button", { name: "Mois suivant" }).click();
  await calendrier.getByRole("button", { name: new RegExp(`^${libelleJour(jour)} :`) }).click();

  await mois.getByLabel("Nouvelle tâche", { exact: true }).fill(`dentiste ${nom}`);
  await expect(mois.getByLabel("Échéance de la nouvelle tâche")).toHaveValue(jour);
  await mois.getByRole("button", { name: "Ajouter la tâche" }).click();
  await expect(page.getByRole("region", { name: `Tâches du ${libelleJour(jour)}` }).getByRole("checkbox", { name: `dentiste ${nom}` })).toBeVisible();
  await expect(calendrier.getByRole("button", { name: `${libelleJour(jour)} : 1 tâche` })).toBeVisible();
  // La liste en dessous suit
  await expect(page.getByRole("region", { name: "Prochainement" }).getByRole("checkbox", { name: `dentiste ${nom}` })).toBeVisible();
});

test("objectifs : la note du jour est à côté des tâches sur ordinateur seulement", async ({ page }, info) => {
  await page.goto("/objectifs");
  const note = page.getByRole("complementary", { name: "Note du jour" });
  if (info.project.name === "iphone") await expect(note).toBeHidden();
  else await expect(note.getByRole("textbox", { name: "Note du jour" })).toBeVisible();
});

import { expect, test } from "./outils";

// Jour fixe dans le passé, propre à chaque appareil : les deux projets (ordinateur, téléphone)
// partagent la même base de test sans se gêner.
test("note du jour : écrire, valider, annuler, refuser", async ({ page }, info) => {
  const jour = info.project.name === "iphone" ? "2020-02-11" : "2020-02-10";
  await page.goto(`/note?date=${jour}`);
  await expect(page.getByRole("heading", { level: 1, name: "Note du jour" })).toBeVisible();

  await page.getByRole("textbox", { name: "Note du jour" }).fill("- [ ] réviser le TD 3 demain ~2h\nIdée: une vidéo d'application");
  await page.getByRole("button", { name: "Ajouter", exact: true }).click();
  await expect(page.getByRole("status")).toHaveText("Ajouté. 2 propositions à valider.");
  await expect(page.getByRole("textbox", { name: "Note du jour" })).toHaveValue("");

  const aValider = page.getByRole("list", { name: "Propositions à valider" });
  const tache = aValider.getByRole("listitem", { name: "Tâche : réviser le TD 3" });
  await expect(tache.getByText("2 h")).toBeVisible();
  await tache.getByRole("button", { name: "Valider" }).click();

  const traitees = page.getByRole("list", { name: "Propositions traitées" });
  await expect(traitees.getByText("Validée, ajoutée aux tâches")).toBeVisible();
  await traitees.getByRole("button", { name: "Annuler" }).click();
  await expect(aValider.locator(":scope > li")).toHaveCount(2);

  await aValider.getByRole("listitem", { name: /^Idée/ }).getByRole("button", { name: "Refuser" }).click();
  await expect(traitees.getByText("Refusée")).toBeVisible();

  await page.reload();
  await expect(page.getByRole("list", { name: "Propositions à valider" }).locator(":scope > li")).toHaveCount(1);
});

test("note du jour : un examen va sur la page École, une tâche dans Objectifs", async ({ page }, info) => {
  const jour = info.project.name === "iphone" ? "2020-02-13" : "2020-02-12";
  const examen = `partiel ${info.project.name}`;
  const tache = `rappeler le garage ${info.project.name}`;
  await page.goto(`/note?date=${jour}`);
  await page.getByRole("textbox", { name: "Note du jour" }).fill(`Examen: ${examen} le 3/3\n- [ ] ${tache}`);
  await page.getByRole("button", { name: "Ajouter", exact: true }).click();
  const aValider = page.getByRole("list", { name: "Propositions à valider" });
  await aValider.getByRole("listitem", { name: `Examen : ${examen}` }).getByRole("button", { name: "Valider" }).click();
  await aValider.getByRole("listitem", { name: `Tâche : ${tache}` }).getByRole("button", { name: "Valider" }).click();
  const traitees = page.getByRole("list", { name: "Propositions traitées" });
  await expect(traitees.getByText("Validée, ajouté à la page École")).toBeVisible();
  await expect(traitees.getByText("Validée, ajoutée aux tâches (page Objectifs)")).toBeVisible();

  await page.goto("/objectifs");
  await expect(page.getByRole("checkbox", { name: tache })).toBeVisible();
  await page.goto("/ecole");
  await expect(page.getByText(examen)).toBeVisible();
});

test("note du jour : retoucher une proposition avant de la valider", async ({ page }, info) => {
  const jour = info.project.name === "iphone" ? "2020-02-15" : "2020-02-14";
  const titre = `retoucher ${info.project.name}`;
  await page.goto(`/note?date=${jour}`);
  await page.getByRole("textbox", { name: "Note du jour" }).fill(`- [ ] ${titre} ~2h`);
  await page.getByRole("button", { name: "Ajouter", exact: true }).click();

  const carte = page.getByRole("list", { name: "Propositions à valider" }).getByRole("listitem", { name: `Tâche : ${titre}` });
  await carte.getByRole("button", { name: "Modifier" }).click();
  const retouches = carte.getByRole("group", { name: `Retouches de « ${titre} »` });
  await retouches.getByLabel("Titre").fill(`${titre} corrigé`);
  await retouches.getByLabel("Durée (min)").fill("45");
  await retouches.getByLabel("Priorité").selectOption("1");
  await carte.getByRole("button", { name: "Valider" }).click();

  const validee = page.getByRole("list", { name: "Propositions traitées" }).getByRole("listitem", { name: `Tâche : ${titre} corrigé` });
  await expect(validee.getByText("45 min")).toBeVisible();
  await expect(validee.getByText("priorité 1")).toBeVisible();
});

test("note du jour : un rendez-vous, son heure retouchée, va dans l'agenda", async ({ page }, info) => {
  const jour = info.project.name === "iphone" ? "2020-02-17" : "2020-02-16";
  const titre = `dentiste ${info.project.name}`;
  await page.goto(`/note?date=${jour}`);
  await page.getByRole("textbox", { name: "Note du jour" }).fill(`rdv ${titre} 14h`);
  await page.getByRole("button", { name: "Ajouter", exact: true }).click();

  const carte = page.getByRole("list", { name: "Propositions à valider" }).getByRole("listitem", { name: `Rendez-vous : ${titre}` });
  await expect(carte.getByText("14:00")).toBeVisible();
  await carte.getByRole("button", { name: "Modifier" }).click();
  await carte.getByRole("group", { name: `Retouches de « ${titre} »` }).getByLabel("Fin").fill("15:30");
  await carte.getByRole("button", { name: "Valider" }).click();

  const validee = page.getByRole("list", { name: "Propositions traitées" }).getByRole("listitem", { name: `Rendez-vous : ${titre}` });
  await expect(validee.getByText("14:00–15:30")).toBeVisible();
  await expect(validee.getByText("Validée, ajouté à l'agenda")).toBeVisible();
});

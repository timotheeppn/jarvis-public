import { allerParLeMenu, expect, montrerOnglets, test } from "./outils";

test("créer un objectif, ajouter et cocher des tâches fait avancer la barre", async ({
  page,
}) => {
  const titre = `Passer le PPL (${test.info().project.name}, essai ${test.info().retry})`; // unique même si la CI relance
  await page.goto("/objectifs");
  await page.getByRole("button", { name: "Nouvel objectif" }).click();
  const fenetre = page.getByRole("dialog", { name: "Nouvel objectif" });
  await fenetre.getByRole("button", { name: "Créer l'objectif" }).click();
  await expect(fenetre.getByRole("alert")).toContainText("Donne un titre");
  await fenetre.getByLabel("Titre").fill(titre);
  await fenetre.getByLabel("Domaine").selectOption({ label: "Pilote" });
  await fenetre.getByRole("button", { name: "Créer l'objectif" }).click();
  await expect(fenetre).toBeHidden();
  const carte = page.getByRole("article", { name: titre });
  await carte.getByRole("button", { name: titre }).click();
  const champ = carte.getByLabel("Nouvelle tâche");
  await champ.fill("Visite médicale");
  await champ.press("Enter");
  await expect(
    carte.getByRole("checkbox", { name: "Visite médicale" }),
  ).toBeVisible();
  await champ.fill("Anglais");
  await champ.press("Enter");
  // Attendre l'ajout d'« Anglais » : sinon le rafraîchissement qui suit peut annuler la case cochée.
  await expect(carte.getByRole("checkbox", { name: "Anglais" })).toBeVisible();
  await carte.getByRole("checkbox", { name: "Visite médicale" }).check();
  await expect(
    carte.getByRole("img", { name: "Avancement : 50 % des tâches faites" }),
  ).toBeVisible();
  await carte.getByRole("button", { name: "Supprimer « Anglais »" }).click();
  await expect(
    carte.getByRole("img", { name: "Avancement : 100 % des tâches faites" }),
  ).toBeVisible();
  await carte.getByRole("button", { name: "Annuler" }).click();
  await expect(carte.getByRole("checkbox", { name: "Anglais" })).toBeVisible();
  await expect(
    carte.getByRole("img", { name: "Avancement : 50 % des tâches faites" }),
  ).toBeVisible();
  // La carte Objectifs de l'accueil reflète les objectifs (elle affichait « — » en dur).
  if (test.info().project.name === "iphone") return; // pas de carte Objectifs sur l'accueil du téléphone
  await page.goto("/");
  await expect(
    page.getByRole("link", { name: /^Objectifs : \d+ actifs?( ·|$)/ }),
  ).toBeVisible();
});

test("bilan : les valeurs de l'axe des histogrammes ne sont pas coupées", async ({ page, request, baseURL }) => {
  // Par l'API : après un ajout dans la page, elle se relit, et WebKit fait alors échouer le `goto` suivant.
  const r = await request.post(`/api/jarvis/concentration/ajouter`, { headers: { Origin: baseURL! }, data: { minutes: 620, domaine: "ecole" } }); // « 10 h 20 » : libellé long
  expect(r.ok()).toBe(true);
  await page.goto("/bilan");
  const debuts = await page
    .getByRole("img", { name: /^Concentration par jour :/ })
    .locator("text")
    .evaluateAll((l) => l.map((t) => (t as SVGTextElement).getBBox().x));
  expect(debuts.length).toBeGreaterThan(3);
  for (const x of debuts) expect(x).toBeGreaterThanOrEqual(0);
});

test("sport : ajouter puis supprimer une séance", async ({ page }) => {
  await page.goto("/");
  await montrerOnglets(page);
  await page.getByRole("link", { name: /^Santé :/ }).click();
  await expect(
    page.getByRole("heading", { level: 1, name: "Santé" }),
  ).toBeVisible();
  const formulaire = page.getByRole("form", { name: "Ajouter une séance" });
  await formulaire.getByLabel("Catégorie").selectOption("Plein air · piste");
  await formulaire.getByLabel("Durée (min)").fill("40");
  await formulaire
    .getByLabel("Détail (facultatif)")
    .fill(`fractionné ${test.info().project.name}`);
  await formulaire.getByRole("button", { name: "Ajouter la séance" }).click();
  await expect(formulaire.getByRole("status")).toHaveText(
    "Séance ajoutée : Plein air · piste, 40 min.",
  );
  const liste = page.getByRole("list", { name: "Séances récentes" });
  const ligne = liste
    .getByRole("listitem")
    .filter({ hasText: `fractionné ${test.info().project.name}` });
  await expect(ligne).toBeVisible();
  await ligne.getByRole("button", { name: /Supprimer la séance/ }).click();
  await expect(ligne).toHaveCount(0);
});

test("sport : pesées datées (historique 2025) et nuit notée après coup", async ({
  page,
}) => {
  await page.goto("/sport");
  const pesee = page.getByRole("form", { name: "Ajouter une pesée" });
  await pesee.getByLabel("Date").fill("2025-03-12");
  await pesee.getByLabel("Poids (kg)").fill("74,2");
  await pesee.getByRole("button", { name: "Ajouter la pesée" }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "Pesée du" }),
  ).toContainText("74,2 kg");
  await page.getByText("Coller plusieurs pesées").click();
  await page
    .getByLabel(/Une pesée par ligne/)
    .fill("Date Poids\n01/06/2025 73,1\n2025-09-20;72.5");
  await page.getByRole("button", { name: "Importer" }).click();
  await expect(
    page.getByRole("alert").filter({ hasText: "importée" }),
  ).toContainText("2 pesées importées. 1 ligne non importée");
  const tableau = page.getByRole("table", { name: "Pesées" });
  await expect(tableau.getByRole("row")).toHaveCount(4); // en-tête + 3 pesées
  await expect(
    page.getByRole("img", {
      name: /^Poids sur toute la période, depuis le 12 mars 2025 : dernier 72,5 kg/,
    }),
  ).toBeVisible();
  await tableau
    .getByRole("button", { name: "Supprimer la pesée du 2025-03-12" })
    .click();
  await expect(tableau.getByRole("row")).toHaveCount(3);

  const nuit = page.getByRole("form", { name: "Noter une nuit passée" });
  await nuit.getByLabel("Durée").fill("8h15");
  await nuit.getByRole("button", { name: "Enregistrer la nuit" }).click();
  await expect(nuit.getByRole("status")).toContainText("8 h 15");
  await expect(
    page.getByRole("img", { name: /^Sommeil sur 14 jours : dernier 8 h 15/ }),
  ).toBeVisible();
});

test("projet perso : liens rapides NLH, avancée du jour et note", async ({
  page,
}) => {
  await page.goto("/");
  await allerParLeMenu(page, "projet perso", "Projet perso");
  await expect(
    page.getByRole("heading", { level: 1, name: "Projet perso" }),
  ).toBeVisible();
  const nlh = page.getByRole("article", { name: "NLH" });
  const boutique = nlh.getByRole("link", { name: /Boutique \(admin\)/ });
  await expect(boutique).toHaveAttribute("href", "https://admin.example.com");
  await expect(boutique).toHaveAttribute("target", "_blank");
  await expect(boutique).toHaveAttribute("rel", "noopener noreferrer");
  // Modifier une adresse sans toucher au code, avec validation https://
  await nlh.getByRole("button", { name: "Modifier les liens" }).click();
  const messagerie = nlh.getByRole("form", { name: "Lien Messagerie" });
  await messagerie.getByLabel("Adresse de Messagerie").fill("mail.example.org");
  await messagerie.getByRole("button", { name: "Enregistrer" }).click();
  await expect(messagerie.getByRole("alert")).toContainText("https://");
  const adresse = `https://mail.example.org/?${test.info().project.name}-${test.info().retry}`;
  await messagerie.getByLabel("Adresse de Messagerie").fill(adresse);
  await messagerie.getByRole("button", { name: "Enregistrer" }).click();
  await nlh.getByRole("button", { name: "Terminé" }).click();
  await expect(nlh.getByRole("link", { name: /Messagerie/ })).toHaveAttribute(
    "href",
    adresse,
  );
  // Avancée du jour et note datée
  const jour = nlh.getByRole("form", { name: "Avancée NLH du jour" });
  await jour.getByLabel("Avancée du jour").fill("Fiches produit");
  await jour.getByLabel("Avancement (%)").fill("35");
  await jour.getByRole("button", { name: "Enregistrer" }).click();
  await expect(
    nlh.getByRole("img", { name: "NLH : 35 % d'avancement" }),
  ).toBeVisible();
  await nlh
    .getByLabel("Nouvelle note NLH")
    .fill(`Appel fournisseur ${test.info().project.name}`);
  await nlh.getByRole("button", { name: "Noter" }).click();
  await expect(nlh.getByRole("list", { name: "Notes NLH" })).toContainText(
    `Appel fournisseur ${test.info().project.name}`,
  );
});

test("pilote : badge de date limite proche et statut en un clic", async ({
  page,
}) => {
  await page.goto("/");
  // Une base neuve n'a aucun lien Pilote : le test crée le sien.
  const titreLien = `Pilotest ${test.info().project.name} ${test.info().retry}`;
  const lien = await page.request.post("/api/jarvis/pilote/liens", {
    headers: { Origin: new URL(page.url()).origin },
    data: {
      titre: titreLien,
      url: "https://www.pilotest.com/fr",
      categorie: "Préparation",
    },
  });
  expect(lien.ok()).toBeTruthy();
  await allerParLeMenu(page, "pilote", "Pilote");
  await expect(
    page.getByRole("heading", { level: 1, name: "Pilote" }),
  ).toBeVisible();
  await expect(page.getByRole("link", { name: titreLien })).toHaveAttribute(
    "target",
    "_blank",
  );
  const nom = `Cadets e2e ${test.info().project.name} ${test.info().retry}`;
  const dans10j = new Date(Date.now() + 10 * 86400000).toLocaleDateString(
    "sv-SE",
    { timeZone: "Europe/Paris" },
  );
  await page.getByText("Ajouter un programme").click();
  const formulaire = page.getByRole("form", { name: "Ajouter un programme" });
  await formulaire.getByLabel("Nom").fill(nom);
  await formulaire.getByLabel("Date limite").fill(dans10j);
  await formulaire.getByRole("button", { name: "Ajouter" }).click();
  const carte = page.getByRole("article", { name: nom });
  await expect(carte.getByText("Clôture dans 10 j")).toBeVisible();
  await carte.getByRole("button", { name: "Candidature ouverte" }).click();
  await expect(carte.getByLabel(`Statut de ${nom}`)).toHaveValue(
    "Candidature ouverte",
  );
  await carte.getByLabel(`Statut de ${nom}`).selectOption("Fermé");
  await expect(carte).toBeHidden(); // les programmes fermés sont masqués par défaut
});

test("école : un cours, un devoir pour aujourd'hui, coché", async ({
  page,
}) => {
  await page.goto("/");
  await montrerOnglets(page);
  await page.getByRole("link", { name: /^École :/ }).click();
  await expect(
    page.getByRole("heading", { level: 1, name: "École" }),
  ).toBeVisible();
  const code = test.info().project.name === "ordinateur" ? "IA01" : "IA02";
  const cours = page.getByRole("form", { name: "Ajouter un cours" });
  await cours.getByLabel("Code du cours").fill(code);
  await cours.getByLabel("Intitulé du cours").fill("Intelligence artificielle");
  await cours.getByLabel("Semestre").fill("A26");
  await cours.getByRole("button", { name: "Ajouter le cours" }).click();
  await expect(page.getByRole("list", { name: "Cours" })).toContainText(code);
  const form = page.getByRole("form", {
    name: "Ajouter un devoir ou un examen",
  });
  const titre = `TD ${test.info().project.name}`;
  await form.getByLabel("Intitulé").fill(titre);
  await form
    .getByLabel("À rendre le")
    .fill(new Date().toLocaleDateString("sv-SE", { timeZone: "Europe/Paris" }));
  await form
    .getByLabel("Cours (facultatif)")
    .selectOption({ label: `${code} — Intelligence artificielle` });
  await form.getByRole("button", { name: "Ajouter le devoir" }).click();
  const devoirs = page.getByRole("list", { name: "Devoirs à rendre" });
  await expect(
    devoirs.getByRole("listitem").filter({ hasText: titre }),
  ).toContainText(`${code} · Aujourd'hui`);
  await devoirs.getByRole("checkbox", { name: `${titre} fait` }).click(); // la ligne part dans « rendus »
  await expect(
    page.getByRole("list", { name: "Devoirs rendus" }),
  ).toContainText(titre);
});

test("finances : revenus et frais fixes détaillés donnent la date d'un projet", async ({
  page,
}) => {
  const nom = `Permis ${test.info().project.name}`;
  await page.goto("/");
  await allerParLeMenu(page, "finan", "Finances et projets");
  await expect(
    page.getByRole("heading", { level: 1, name: "Finances et projets" }),
  ).toBeVisible();
  // Banque pas configurée (tests sans BANQUE_*) : la section le dit, sans erreur
  await expect(page.getByRole("region", { name: "Banque" })).toContainText("Aucune banque reliée");
  // 2 000 € de salaire − 500 € de loyer : 1 500 € à mettre de côté chaque mois
  const salaire = page.getByLabel("Salaire par mois (€)");
  await salaire.fill("2000");
  await salaire.press("Enter");
  const loyer = page.getByLabel("Logement par mois (€)");
  await loyer.fill("500");
  await loyer.press("Enter");
  await expect(page.getByTestId("capacite")).toContainText("1 500,00 €");
  // Seuil des livrets très haut : les livrets des autres appareils (même base) ne financent
  // aucun projet de ce test, et le plan dit qu'ils sont sous le seuil
  const seuil = page.getByLabel("Seuil des livrets (€)");
  await seuil.fill("1000000");
  await seuil.press("Enter");
  await expect(page.getByLabel("Seuil des livrets (€)")).toHaveValue("1000000");
  await expect(page.getByRole("list", { name: "Constats du plan" })).toBeVisible();
  // Un frais fixe se détaille en lignes (ici à 0 € : le total des autres tests ne bouge pas)
  const mutuelle = `Mutuelle ${test.info().project.name}`;
  await page.getByRole("button", { name: /^Santé/ }).click();
  const ajout = page.getByRole("form", { name: "Ajouter une ligne à Santé" });
  await ajout.getByRole("textbox", { name: "Nouvelle ligne de Santé", exact: true }).fill(mutuelle);
  await ajout.getByRole("button", { name: "Ajouter à Santé" }).click();
  await expect(page.getByRole("list", { name: "Détail de Santé" }).getByLabel(`Nom de la ligne ${mutuelle}`)).toBeVisible();

  // Un frais fixe ajouté (à 0 €) se supprime après confirmation
  const forfait = `Forfait ${test.info().project.name}`;
  const ajoutFrais = page.getByRole("form", { name: "Ajouter un frais fixe" });
  await ajoutFrais.getByLabel("Nom du nouveau frais fixe").fill(forfait);
  await ajoutFrais.getByLabel("Montant du nouveau frais fixe (€)").fill("0");
  await ajoutFrais.getByRole("button", { name: /Ajouter/ }).click();
  const supprimerFrais = page.getByRole("button", { name: `Supprimer le frais fixe ${forfait}` });
  await expect(supprimerFrais).toBeVisible();
  page.once("dialog", (d) => d.accept());
  await supprimerFrais.click();
  await expect(supprimerFrais).toHaveCount(0);

  const nouveau = page.getByRole("form", { name: "Nouveau projet" });
  await nouveau.getByLabel("Nom").fill(nom);
  await nouveau.getByLabel("Montant visé (€)").fill("3000");
  await nouveau.getByLabel("Descriptif (facultatif)").fill("20 h de conduite");
  await nouveau.getByRole("button", { name: "Ajouter" }).click();
  const carte = page.getByRole("listitem").filter({ has: page.getByRole("heading", { name: nom }) });
  await expect(carte).toContainText("20 h de conduite");
  await expect(carte).toContainText(/Atteint (ce mois-ci|en .* · dans \d+ mois)/);

  const cote = carte.getByRole("form", { name: `Mettre de côté pour ${nom}` });
  await cote.getByRole("textbox").fill("abc");
  await cote.getByRole("button", { name: "Mettre de côté" }).click();
  await expect(carte.getByRole("alert")).toContainText("montant");
  await cote.getByRole("textbox").fill("500");
  await cote.getByRole("button", { name: "Mettre de côté" }).click();
  await expect(carte).toContainText("500,00 € sur 3 000,00 €");
  await expect(carte.getByRole("img", { name: `${nom} : 17 % mis de côté` })).toBeVisible();

  // Modifier le projet : nouveau montant visé
  await carte.getByRole("button", { name: `Modifier le projet ${nom}` }).click();
  const edition = carte.getByRole("form", { name: `Modifier ${nom}` });
  await edition.getByLabel("Montant visé (€)").fill("2000");
  await expect(edition.getByLabel("Descriptif (facultatif)")).toHaveValue("20 h de conduite");
  await edition.getByLabel("Descriptif (facultatif)").fill("20 h de conduite et casque");
  await edition.getByRole("button", { name: "Enregistrer" }).click();
  await expect(carte).toContainText("500,00 € sur 2 000,00 €");
  await expect(edition).toHaveCount(0);
  await expect(carte).toContainText("20 h de conduite et casque");

  // Épargne possible : enregistrée (au-dessus de 1 500 € pour ne pas gêner les autres appareils)
  // L'enregistrement se lit dans la réponse, pas après un rechargement : les autres appareils
  // tournent en même temps sur la même base et remettent ce réglage à vide
  const max = page.getByLabel("Épargne possible par mois (€)");
  await max.fill("5000");
  const [reponse] = await Promise.all([page.waitForResponse((r) => r.url().includes("finances/epargne/max")), max.press("Enter")]);
  expect((await reponse.json()).epargne_max_centimes).toBe(500000);
  await expect(page.getByTestId("capacite")).toContainText("1 500,00 €");
  await page.getByLabel("Épargne possible par mois (€)").fill("");
  await page.getByLabel("Épargne possible par mois (€)").press("Enter");

  // Livret : ajouté, puis son solde se met à jour dans la liste
  const livret = `Livret ${test.info().project.name}`;
  const nouveauLivret = page.getByRole("form", { name: "Nouveau livret" });
  await nouveauLivret.getByLabel("Nom").fill(livret);
  await nouveauLivret.getByLabel("Solde (€)").fill("1000");
  await nouveauLivret.getByRole("button", { name: "Ajouter" }).click();
  const solde = page.getByLabel(`Solde ${livret} (€)`);
  await expect(solde).toHaveValue("1000");
  await solde.fill("1200");
  await solde.press("Enter");
  await expect(page.getByRole("list", { name: "Livrets" })).toContainText(livret);
  await expect(page.getByTestId("plan-epargne")).toContainText("sous ton seuil");
  await expect(page.getByTestId("plan-epargne")).toContainText("Matelas (livrets)");

  await carte.getByRole("button", { name: `Archiver le projet ${nom}` }).click();
  await expect(page.getByRole("heading", { name: nom })).toHaveCount(0);
});

test("bilan : résumé texte, graphiques accessibles, 7 et 30 jours", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Parler à Jarvis" }).click();
  await page.getByLabel("Ta question").fill("ouvre bilan");
  await page.getByRole("button", { name: "Envoyer" }).click();
  await expect(
    page.getByRole("heading", { level: 1, name: "Bilan" }),
  ).toBeVisible();
  await expect(page.getByTestId("resume-bilan")).toContainText(
    /^Du .* au .* de concentration/,
  );
  await expect(
    page.getByRole("img", { name: /^Concentration par jour : .* 7 jours/ }),
  ).toBeVisible();
  await page.getByRole("radio", { name: "30 jours" }).click();
  await expect(page.getByRole("radio", { name: "30 jours" })).toHaveAttribute(
    "aria-checked",
    "true",
  );
  await expect(
    page.getByRole("img", {
      name: /^Sport par jour \(hors kiné\) : .* 30 jours/,
    }),
  ).toBeVisible();
});

test("accueil : concentration ajoutée à la main, champs du jour et to-do NLH", async ({
  page,
}) => {
  test.skip(test.info().project.name === "iphone", "sur téléphone, l'accueil est la nébuleuse puis les 7 onglets");
  await page.goto("/");
  const lien = page.getByRole("link", { name: /^Concentration :/ });
  const avant = await lien.getAttribute("aria-label");
  const carte = lien.locator("xpath=ancestor::section[1]");
  await carte.getByRole("button", { name: "Ajouter du temps" }).click();
  await carte.getByLabel("Minutes de concentration").fill("25");
  await carte.getByRole("button", { name: "Ajouter", exact: true }).click();
  await expect(lien).not.toHaveAttribute("aria-label", avant ?? "");
  await expect(
    page.getByRole("list", { name: "Champs du jour" }).getByRole("listitem"),
  ).toHaveCount(5);
  await expect(
    page
      .getByRole("list", { name: "Prochaines tâches NLH" })
      .getByRole("listitem")
      .first(),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: /^Projet perso : NLH \d+\/12( ·|$)/ }),
  ).toBeVisible();
});

test("objectif suivi automatiquement : sommeil mesuré depuis le journal, avec courbe", async ({
  page,
}) => {
  const titre = `Dormir (${test.info().project.name}, ${test.info().retry})`;
  await page.goto("/objectifs");
  await page.getByRole("button", { name: "Nouvel objectif" }).click();
  const fenetre = page.getByRole("dialog", { name: "Nouvel objectif" });
  await fenetre.getByLabel("Titre").fill(titre);
  await fenetre.getByLabel("Domaine").selectOption({ label: "Sport" });
  await fenetre
    .getByLabel("Suivi automatique (facultatif)")
    .selectOption({ label: "Sommeil par nuit (au moins)" });
  await fenetre.getByLabel("Cible", { exact: true }).fill("8");
  await fenetre.getByRole("button", { name: "Créer l'objectif" }).click();
  const carte = page.getByRole("article", { name: titre });
  await expect(carte).toContainText(/cible ≥ 8 h 00|pas encore de donnée/);
  await expect(carte.getByRole("img", { name: /de la cible$/ })).toBeVisible();
});

test("projet perso : la to-do NLH importée se coche", async ({ page }) => {
  await page.goto("/projet-perso");
  const nlh = page.getByRole("article", { name: "NLH" });
  const premiere = nlh
    .getByRole("list", { name: "To-do 1. Bases" })
    .getByRole("checkbox")
    .first();
  await expect(premiere).toBeVisible();
  const avant = await nlh.getByText(/\d+\/12 faites/).textContent();
  await premiere.click();
  await expect(nlh.getByText(/\d+\/12 faites/)).not.toHaveText(avant ?? "");
});

import { allerParLeMenu, expect, montrerOnglets, test } from "./outils";

test.describe.configure({ mode: "serial" });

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

test("chrono : pause et reprise suivies par un second appareil", async ({ page, browser }) => {
  await page.goto("/concentration");
  await page.getByRole("radio", { name: "Chrono" }).click();
  const contexte = await browser.newContext(test.info().project.use);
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

test("bilan : les valeurs de l'axe des histogrammes ne sont pas coupées", async ({ page, request }) => {
  // Par l'API : après un ajout dans la page, elle se relit, et WebKit fait alors échouer le `goto` suivant.
  const origine = "http://127.0.0.1:8540";
  const r = await request.post(`${origine}/api/jarvis/concentration/ajouter`, { headers: { Origin: origine }, data: { minutes: 620, domaine: "ecole" } }); // « 10 h 20 » : libellé long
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

test("concentration : du temps ajouté à la main depuis la page", async ({ page }) => {
  await page.goto("/concentration");
  await page.getByRole("button", { name: "Ajouter du temps" }).click();
  await page.getByLabel("Minutes de concentration").fill("25");
  const envoi = page.waitForResponse((r) => r.url().endsWith("/concentration/ajouter"));
  await page.getByRole("button", { name: "Ajouter", exact: true }).click();
  expect((await envoi).ok()).toBeTruthy();
  await expect(page.getByRole("button", { name: "Ajouter du temps" })).toBeVisible();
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

test("le relais refuse une route inconnue de l'API", async ({ request }) => {
  const r = await request.get("/api/jarvis/workouts");
  expect(r.status()).toBe(404);
});

test("le relais refuse les écritures d'un autre site et les hôtes inconnus", async ({
  request,
  baseURL,
}) => {
  const autreSite = await request.post("/api/jarvis/compagnon/discuter", {
    headers: {
      Origin: "https://site-malveillant.example",
      "Content-Type": "text/plain",
    },
    data: JSON.stringify({ message: "test" }),
  });
  expect(autreSite.status()).toBe(403);
  const sansOrigine = await request.post("/api/jarvis/compagnon/discuter", {
    data: { message: "test" },
  });
  expect(sansOrigine.status()).toBe(403);
  const rebinding = await request.get("/api/jarvis/finances", {
    headers: { Host: `attaquant.example:${new URL(baseURL!).port}` },
  });
  expect(rebinding.status()).toBe(421);
  const page = await request.get("/", {
    headers: { Host: `attaquant.example:${new URL(baseURL!).port}` },
  });
  expect(page.status()).toBe(421);
  const legitime = await request.post("/api/jarvis/compagnon/discuter", {
    headers: { Origin: new URL(baseURL!).origin },
    data: { message: "Où j'en suis ?" },
  });
  expect(legitime.status()).toBe(200);
  expect((await request.get("/")).headers()["x-frame-options"]).toBe("DENY");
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

test("accueil : passer au tableau de bord depuis Personnalisation, sans nébuleuse, puis revenir à Jarvis", async ({ page }, info) => {
  await page.goto("/personnalisation");
  await page.getByRole("radio", { name: "Tableau de bord" }).check();
  await page.goto("/");
  for (const nom of ["Agenda et tâches", "Ma journée", "Tâches", "Concentration"]) {
    await expect(page.getByRole("region", { name: nom, exact: true })).toBeVisible();
  }
  // Les 7 onglets principaux, chacun avec son lien
  const haut = page.locator(".deux-vues-haut");
  for (const nom of ["Agenda et objectifs", "École", "Pilote", "Santé", "Finances", "Bilan"]) {
    await expect(haut.getByRole("link", { name: new RegExp(`^${nom} :`) })).toBeVisible();
  }
  await expect(haut.getByRole("link", { name: "Concentration" })).toBeVisible();
  await expect(page.locator("canvas:not(.orbe canvas)")).toHaveCount(0); // plus de nébuleuse, seulement l'orbe du cadran
  // Le minuteur se lance et s'arrête depuis la carte
  const minuteur = page.getByRole("region", { name: "Concentration", exact: true });
  await minuteur.getByLabel("Domaine").selectOption({ label: "École" });
  await minuteur.getByRole("button", { name: "Commencer" }).click();
  await minuteur.getByRole("button", { name: "Arrêter" }).click();
  await expect(minuteur.getByRole("button", { name: "Commencer" })).toBeVisible();
  await page.getByRole("button", { name: "Parler à Jarvis" }).click();
  await expect(page.locator("#question-jarvis")).toBeFocused();
  await page.getByRole("button", { name: "Fermer la discussion" }).click();
  await expect(page.locator("#question-jarvis")).toHaveCount(0);
  if (info.project.name === "ordinateur") {
    // Vue du bas : les 8 pages sans carte en haut
    await page.keyboard.press("PageDown");
    await expect(page.locator(".deux-vues")).toHaveAttribute("data-vue", "2");
    const cartes = page.getByRole("navigation", { name: "Autres pages" });
    await expect(cartes.getByRole("link")).toHaveCount(8);
    await expect(cartes.getByRole("link", { name: /Finances/ })).toHaveCount(0);
  }
  await page.goto("/personnalisation");
  await page.getByRole("radio", { name: "Jarvis (nébuleuse)" }).check();
  await page.goto("/");
  await expect(page.locator("canvas")).not.toHaveCount(0);
  await expect(page.getByRole("button", { name: "Parler à Jarvis" })).toBeVisible();
});

test("accueil nébuleuse et cartes : les 6 domaines autour de Jarvis, et le bouton Menu ramène d'où l'on vient", async ({ page }, info) => {
  test.skip(info.project.name !== "ordinateur", "sur téléphone, c'est le même accueil que Jarvis");
  await page.goto("/personnalisation");
  await page.getByRole("radio", { name: "Nébuleuse et cartes" }).check();
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Parler à Jarvis" })).toBeVisible();
  const [gauche, droite] = ["Domaines de gauche", "Domaines de droite"].map((name) => page.getByRole("navigation", { name }));
  for (const nom of ["École", "Santé", "Concentration"]) await expect(gauche.getByRole("link", { name: new RegExp(`^${nom}`) })).toBeVisible();
  for (const nom of ["Remplir ma journée", "Objectifs", "Projet perso"]) await expect(droite.getByRole("link", { name: new RegExp(`^${nom}`) })).toBeVisible();
  await expect(gauche.getByRole("link")).toHaveCount(3);
  await expect(droite.getByRole("link")).toHaveCount(3);
  await droite.getByRole("link", { name: /^Objectifs/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Objectifs" })).toBeVisible();
  const vues = page.locator(".deux-vues");
  const retour = page.getByRole("link", { name: /^Retour au menu/ });
  await retour.click();
  await expect(vues).toHaveAttribute("data-vue", "1");
  // Finances a sa carte en bas, mais elle est ouverte depuis le haut : le retour se fait en haut
  await page.getByRole("navigation", { name: "Autres accès" }).getByRole("button", { name: "Toutes les pages" }).click();
  await page.getByRole("dialog", { name: "Menu" }).getByRole("combobox").fill("finances");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { level: 1, name: "Finances et projets" })).toBeVisible();
  await retour.click();
  await expect(vues).toHaveAttribute("data-vue", "1");
  // Ouverte directement, elle revient sur sa carte, en bas
  await page.goto("/bilan");
  await retour.click();
  await expect(vues).toHaveAttribute("data-vue", "2");
});

test("accueil sur téléphone : la nébuleuse seule, puis les onglets d'un glissé, et retour par Jarvis", async ({ page }, info) => {
  test.skip(info.project.name !== "iphone", "téléphone seulement");
  await page.goto("/");
  const vues = page.locator(".deux-vues");
  const cartes = page.getByRole("navigation", { name: "Onglets principaux" });
  await expect(page.getByRole("button", { name: "Parler à Jarvis" })).toBeInViewport();
  await expect(cartes).not.toBeInViewport();
  expect(await page.evaluate(() => document.scrollingElement!.scrollHeight - innerHeight)).toBeLessThanOrEqual(0);
  const glisser = (de: number, a: number) =>
    page.evaluate(
      ([de, a]) => {
        const cible = document.elementFromPoint(200, 300)!;
        // Événements simples portant les points touchés : WebKit interdit `new Touch()`.
        const envoyer = (type: string, touches: object[], y: number) =>
          cible.dispatchEvent(Object.assign(new Event(type, { bubbles: true }), { touches, changedTouches: [{ clientX: 200, clientY: y }] }));
        envoyer("touchstart", [{ clientX: 200, clientY: de }], de);
        envoyer("touchend", [], a);
      },
      [de, a],
    );
  await glisser(600, 300);
  await expect(vues).toHaveAttribute("data-vue", "2");
  await expect(cartes.getByRole("link")).toHaveCount(6);
  await expect(cartes.getByRole("link", { name: /^Projet perso/ })).toBeInViewport();
  await page.waitForTimeout(1000); // la pause qui absorbe l'inertie
  await glisser(300, 600);
  await expect(vues).toHaveAttribute("data-vue", "1");
  // Le bouton fait la même chose ; une page ouverte d'une carte y ramène ; l'onglet Jarvis revient en haut
  await montrerOnglets(page);
  await cartes.getByRole("link", { name: /^Objectifs/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Objectifs" })).toBeVisible();
  await page.getByRole("link", { name: /^Retour au menu/ }).click();
  await expect(vues).toHaveAttribute("data-vue", "2");
  await page.getByRole("navigation", { name: "Navigation principale" }).getByRole("link", { name: "Jarvis" }).click();
  await expect(vues).toHaveAttribute("data-vue", "1");
});

test("accueil Jarvis : deux vues distinctes, Jarvis puis le tableau de bord, au défilement", async ({ page }, info) => {
  test.skip(info.project.name !== "ordinateur", "grand écran en paysage (Jarvis tient sur un écran)");
  await page.goto("/");
  const vues = page.locator(".deux-vues");
  const titre = page.getByRole("navigation", { name: "Autres pages" });
  await expect(page.getByRole("button", { name: "Parler à Jarvis" })).toBeVisible();
  await expect(titre).not.toBeInViewport();
  // Un geste vers le bas : bascule complète vers la vue 2, Jarvis devient inerte
  await page.mouse.move(640, 360);
  await page.mouse.wheel(0, 120);
  await expect(vues).toHaveAttribute("data-vue", "2");
  await expect(titre).toBeInViewport();
  await expect(titre.getByRole("link")).toHaveCount(8);
  await expect(page.getByRole("region", { name: "Ma journée" })).toHaveCount(0); // seulement les 8 cartes
  await expect(page.locator(".deux-vues-haut")).toHaveAttribute("inert"); // ni focus ni clic sur Jarvis
  await expect(page.getByRole("navigation", { name: "Domaines", exact: true })).toHaveCount(0);
  // Vers le haut : retour complet à Jarvis (après la pause qui absorbe l'inertie)
  await page.waitForTimeout(1000);
  await page.mouse.wheel(0, -120);
  await expect(vues).toHaveAttribute("data-vue", "1");
  await expect(page.getByRole("button", { name: "Parler à Jarvis" })).toBeVisible();
  // Page suivante au clavier, puis une des 8 grandes cartes
  await page.waitForTimeout(1000);
  await page.keyboard.press("PageDown");
  await expect(vues).toHaveAttribute("data-vue", "2");
  await page.getByRole("navigation", { name: "Autres pages" }).getByRole("link", { name: /Personnalisation/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Personnalisation" })).toBeVisible();
});

test("accueil Jarvis : pas de grandes cartes du PC sur téléphone et iPad en portrait", async ({ page }, info) => {
  test.skip(!["iphone", "ipad-portrait"].includes(info.project.name), "téléphone et iPad en portrait seulement");
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Parler à Jarvis" })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Autres pages" })).toBeHidden();
});

test("bouton Menu : les grandes cartes reviennent sur les cartes, les autres pages sur Jarvis", async ({ page }, info) => {
  test.skip(info.project.name !== "ordinateur", "grand écran en paysage");
  await page.goto("/");
  await page.keyboard.press("PageDown");
  const vues = page.locator(".deux-vues");
  await expect(vues).toHaveAttribute("data-vue", "2");
  const cartes = page.getByRole("navigation", { name: "Autres pages" });
  // Aperçus : un chiffre clé dans les cartes (Système et Ce que Jarvis sait ont toujours des données)
  await expect(cartes.getByRole("link", { name: /Système/ })).toContainText(/bonne santé|À vérifier/);
  await expect(cartes.getByRole("link", { name: /Ce que Jarvis sait/ })).toContainText(/règles à ta main/);
  await cartes.getByRole("link", { name: /Finances/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Finances et projets" })).toBeVisible();
  await page.getByRole("link", { name: /^Retour au menu/ }).click();
  await expect(vues).toHaveAttribute("data-vue", "2");
  await expect(page.getByRole("navigation", { name: "Autres pages" })).toBeInViewport();
  // Une page du haut ouverte pendant que l'accueil est sur les cartes : Menu remonte sur Jarvis
  await page.goto("/journal");
  await page.getByRole("link", { name: /^Retour au menu/ }).click();
  await expect(vues).toHaveAttribute("data-vue", "1");
  await expect(page.getByRole("button", { name: "Parler à Jarvis" })).toBeInViewport();
  // Depuis une carte de Jarvis (vue 1), on revient aussi sur Jarvis
  await page.getByRole("link", { name: /^Concentration :/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Concentration" })).toBeVisible();
  await page.getByRole("link", { name: /^Retour au menu/ }).click();
  await expect(vues).toHaveAttribute("data-vue", "1");
});

test("le bouton Menu a la même place sur toutes les pages, sur la largeur du contenu", async ({ page }) => {
  for (const chemin of ["/sport", "/concentration", "/objectifs", "/bilan", "/note"]) {
    await page.goto(chemin);
    const retour = (await page.getByRole("link", { name: "Retour au menu" }).boundingBox())!;
    const contenu = (await page.locator("div:has(> h1), div:has(> header h1), div:has(> div h1)").last().boundingBox())!;
    expect(Math.abs(retour.x - contenu.x)).toBeLessThanOrEqual(1);
    expect(Math.abs(retour.width - contenu.width)).toBeLessThanOrEqual(1);
  }
});

test("une page s'ouvre depuis la carte touchée et s'y referme, selon l'accueil choisi", async ({ page }) => {
  // Relève les transitions : le sens et la place de la carte.
  await page.addInitScript(() => {
    const releve: string[][] = [];
    Object.assign(window, { releve });
    new MutationObserver(() => {
      const { dataset, style } = document.documentElement;
      if (dataset.transition) releve.push([dataset.transition, style.getPropertyValue("--carte")]);
    }).observe(document, { subtree: true, attributes: true, attributeFilter: ["data-transition", "style"] });
  });
  const dernier = () => page.evaluate(() => (window as unknown as { releve: string[][] }).releve.at(-1) ?? []);
  const places = new Set<string>();
  for (const visuel of ["cartes", "tableau"]) {
    await page.context().addCookies([{ name: "jarvis_accueil", value: visuel, url: new URL(page.url() === "about:blank" ? "http://127.0.0.1:8540" : page.url()).origin }]);
    await page.goto("/");
    test.skip(!(await page.evaluate(() => "startViewTransition" in document)), "navigateur sans transitions de vue");
    await montrerOnglets(page);
    // `click` amène la carte à l'écran, et recommence si ses données arrivent (elle est alors remplacée).
    const carte = page.locator('main a[href="/ecole"]:visible').first();
    await carte.click();
    await expect(page).toHaveURL(/\/ecole$/);
    await expect.poll(async () => (await dernier())[0]).toBe("ouvre");
    const [, ouverte] = await dernier();
    expect(ouverte).toMatch(/^inset\(/);
    places.add(ouverte);
    await page.getByRole("link", { name: "Retour au menu" }).click();
    await expect(page).toHaveURL(/\/$/);
    await expect.poll(async () => (await dernier())[0]).toBe("ferme");
  }
  expect(places.size).toBe(2); // une place par accueil
});

test("les courbes des cartes défilent sur les deux nouveaux accueils, et s'arrêtent au toucher", async ({ page, request }) => {
  const peser = async (poids: (number | null)[]) => {
    for (const [j, poids_kg] of poids.entries()) {
      const date = new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Paris" }).format(new Date(Date.now() - j * 86_400_000));
      const r = await request.put(`http://127.0.0.1:8540/api/jarvis/journal/${date}`, { headers: { Origin: "http://127.0.0.1:8540" }, data: { poids_kg } });
      expect(r.ok()).toBe(true);
    }
  };
  await peser([70, 71, 72]);
  for (const visuel of ["cartes", "tableau"]) {
    await page.context().addCookies([{ name: "jarvis_accueil", value: visuel, url: "http://127.0.0.1:8540" }]);
    await page.goto("/");
    await montrerOnglets(page);
    const carrousel = page.locator('[data-onglet="sport"]:visible').getByRole("region", { name: "Tendances sport, poids et sommeil" });
    const actif = carrousel.locator(".carrousel-diapo.actif");
    const debut = await actif.getAttribute("aria-label");
    await expect(actif).not.toHaveAttribute("aria-label", debut!, { timeout: 8000 }); // défile seul
    const suite = carrousel.getByRole("button", { name: /diapositive suivante$/ });
    for (let n = 0; n < 5 && !(await actif.getByText("Poids, 14 jours").isVisible()); n++) await suite.click();
    await expect(actif.getByText("Poids, 14 jours")).toBeVisible();
    const trace = (await actif.locator("svg").boundingBox())!;
    expect(trace.height).toBeGreaterThan(15);
    expect(trace.width).toBeGreaterThan(60);
  }
  await peser([null, null, null]); // les pesées des autres tests se comptent
});

test("bande Menu : les dernières notifications défilent, sans les alertes techniques, et s'arrêtent", async ({ page }) => {
  const maintenant = new Date().toISOString();
  const notif = (id: number, source: string, titre: string, cree_le = maintenant) => ({ id, source, titre, texte: "Détail", lien: null, rdv_id: null, lue: 0, cree_le });
  await page.route("**/api/jarvis/notifications?*", (r) =>
    r.fulfill({ json: { non_lues: 4, notifications: [notif(4, "github", "CI verte"), notif(3, "ecole", "Devoir à rendre jeudi"), notif(2, "veille", "Trois séances cette semaine"), notif(1, "tache", "Vieille tâche", "2020-01-01 10:00:00")] } }),
  );
  await page.goto("/sport");
  const liste = page.getByRole("list", { name: "Dernières notifications" });
  await expect(liste.getByRole("listitem")).toHaveText(["Devoir à rendre jeudi · Détail", "Trois séances cette semaine · Détail"]);
  const etat = () => liste.evaluate((el) => getComputedStyle(el).animationPlayState);
  await page.getByRole("button", { name: "Figer les notifications" }).click();
  expect(await etat()).toBe("paused");
  await page.reload();
  await page.getByRole("button", { name: "Faire défiler les notifications" }).click();
  await page.mouse.move(0, 400);
  await expect.poll(etat).toBe("running");
  // Toucher le texte ramène au menu, comme le reste de la bande.
  const bande = (await page.getByRole("link", { name: "Retour au menu" }).boundingBox())!;
  await page.mouse.click(bande.x + bande.width / 2, bande.y + bande.height / 2);
  await expect(page).toHaveURL(/\/(menu)?$/);
});

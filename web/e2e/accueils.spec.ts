import { expect, montrerOnglets, test } from "./outils";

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

test("les courbes des cartes défilent sur les deux nouveaux accueils, et s'arrêtent au toucher", async ({ page, request, baseURL }) => {
  const peser = async (poids: (number | null)[]) => {
    for (const [j, poids_kg] of poids.entries()) {
      const date = new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Paris" }).format(new Date(Date.now() - j * 86_400_000));
      const r = await request.put(`/api/jarvis/journal/${date}`, { headers: { Origin: baseURL! }, data: { poids_kg } });
      expect(r.ok()).toBe(true);
    }
  };
  await peser([70, 71, 72]);
  for (const visuel of ["cartes", "tableau"]) {
    await page.context().addCookies([{ name: "jarvis_accueil", value: visuel, url: baseURL! }]);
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

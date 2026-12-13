// Page statique, sans React : le `test` de base, sans attente d'hydratation.
import { expect, test } from "@playwright/test";

// Page « Jarvis est éteint » (public/hors-ligne.html, servie par sw.js quand le PC ne répond
// pas) : la note est gardée sur l'appareil, puis envoyée dès que Jarvis répond.
test("PC éteint : la note attend sur l'appareil puis part dans la note du jour", async ({ page }, info) => {
  const texte = `- [ ] note hors ligne ${info.project.name}`;
  await page.goto("/hors-ligne.html");
  await expect(page.getByRole("heading", { level: 1, name: "Jarvis est éteint" })).toBeVisible();

  await page.getByRole("button", { name: "Garder la note" }).click();
  await expect(page.getByRole("status")).toHaveText("Écris quelque chose avant de garder la note.");

  await page.getByRole("textbox", { name: "Écris ta note du jour" }).fill(texte);
  await page.getByRole("button", { name: "Garder la note" }).click();
  await expect(page.getByRole("heading", { name: "1 note en attente" })).toBeVisible();
  await expect(page.getByRole("textbox", { name: "Écris ta note du jour" })).toHaveValue("");

  // Jarvis répond (le serveur de test tourne) : envoi puis ouverture de la note du jour.
  await page.getByRole("button", { name: "Réessayer maintenant" }).click();
  await expect(page).toHaveURL(/\/note$/);
  await expect(page.getByText(texte.slice(6)).first()).toBeVisible();
  expect(await page.evaluate(() => localStorage.getItem("jarvis:notes-en-attente"))).toBe("[]");
});

test("PC éteint : le service worker montre la page « Jarvis est éteint » au lieu d'un écran vide", async ({ page, context, browserName }) => {
  // Playwright WebKit ne sert pas de navigation hors ligne par service worker (« internal
  // error ») ; Safari sur iPhone, lui, le fait. Le parcours est vérifié avec Chromium.
  test.skip(browserName === "webkit", "service worker hors ligne non géré par Playwright WebKit");
  await page.goto("/hors-ligne.html");
  // L'app ne l'enregistre pas sous un navigateur piloté : on le fait ici, comme elle le ferait.
  await page.evaluate(async () => {
    await navigator.serviceWorker.register("/sw.js");
    await navigator.serviceWorker.ready;
  });
  await context.setOffline(true);
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1, name: "Jarvis est éteint" })).toBeVisible();
  await page.goto("/journal");
  await expect(page.getByRole("heading", { level: 1, name: "Jarvis est éteint" })).toBeVisible();
  await context.setOffline(false);
});

test("PC éteint : minuteur en haut et note en bas sur iPhone, côte à côte sur iPad et PC", async ({ page }) => {
  for (const [largeur, hauteur, cote] of [
    [402, 874, false],
    [1024, 1366, true],
    [1366, 1024, true],
  ] as const) {
    await page.setViewportSize({ width: largeur, height: hauteur });
    await page.goto("/hors-ligne.html");
    const minuteur = await page.locator("#minuteur").boundingBox();
    const note = await page.locator("#formulaire").boundingBox();
    if (!minuteur || !note) throw new Error("parties introuvables");
    if (cote) {
      expect(note.x, `${largeur} px : note à droite`).toBeGreaterThan(minuteur.x + minuteur.width - 1);
      expect(Math.abs(note.y - minuteur.y)).toBeLessThan(2);
    } else {
      expect(note.y, `${largeur} px : note sous le minuteur`).toBeGreaterThan(minuteur.y + minuteur.height - 1);
    }
    const deborde = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    expect(deborde, `${largeur} px : rien ne sort de l'écran`).toBeLessThanOrEqual(0);
  }
});

test("PC éteint : une séance chronométrée attend sur l'appareil puis compte dans Jarvis, une seule fois", async ({ page }, info) => {
  // Horloge simulée, il y a 3 heures (un décalage par projet : la base de test est partagée).
  const debut = new Date(Date.now() - 3 * 3600_000 + (info.project.name === "iphone" ? 7 : 0) * 60_000);
  debut.setSeconds(0, 0);
  await page.clock.install({ time: debut });
  await page.goto("/hors-ligne.html");
  const minuteur = page.locator("#minuteur");
  const temps = page.getByRole("timer");

  await minuteur.getByRole("radio", { name: "Pilote" }).click();
  await expect(minuteur.getByRole("radio", { name: "Pilote" })).toHaveAttribute("aria-checked", "true");
  await expect(temps).toHaveText("25:00");
  await minuteur.getByRole("button", { name: "Commencer" }).click();

  await page.clock.fastForward("10:00");
  await expect(temps).toHaveText("15:00");
  await expect(page.locator("#retour")).toBeVisible(); // Jarvis répond, mais la séance reste ici
  await expect(page).toHaveURL(/hors-ligne\.html$/);

  await minuteur.getByRole("button", { name: "Pause" }).click();
  await page.clock.fastForward("05:00");
  await expect(temps).toHaveText("15:00");
  await expect(minuteur.getByText("En pause · Pilote")).toBeVisible();

  // Plein écran : mêmes chiffres, lecture depuis le bouton du bas.
  await minuteur.getByRole("button", { name: "Plein écran" }).click();
  const plein = page.getByRole("dialog", { name: "Minuteur en plein écran" });
  await expect(plein).toBeVisible();
  await expect(plein.locator("#plein-mm")).toHaveText("15");
  await plein.getByRole("button", { name: "Reprendre" }).click();
  await plein.getByRole("button", { name: "Quitter le plein écran" }).click();
  await expect(plein).toBeHidden();

  // Fin du Pomodoro : 25 min travaillées (la pause ne compte pas), envoyées à Jarvis.
  await page.clock.fastForward("15:01");
  await expect(minuteur.getByText("25 min gardées · Pilote")).toBeVisible();
  await expect.poll(() => page.evaluate(() => localStorage.getItem("jarvis:seances-en-attente"))).toBe("[]");
  // Jour et heure tels que le navigateur les voit (son fuseau peut différer de celui du test).
  const [jour, heure] = await page.evaluate((ms) => {
    const d = new Date(ms);
    const p = (n: number) => String(n).padStart(2, "0");
    return [`${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`, `${p(d.getHours())}:${p(d.getMinutes())}`];
  }, debut.getTime());
  const seancesDuJour = async () => {
    const r = await page.request.get(`/api/jarvis/concentration?date=${jour}`);
    const { sessions } = (await r.json()) as { sessions: { heure_debut: string; duree_min: number; domaine: string }[] };
    return sessions.filter((s) => s.duree_min === 25 && s.domaine === "pilote" && s.heure_debut === heure);
  };
  expect(await seancesDuJour()).toHaveLength(1);

  // Un renvoi de la même séance (réseau coupé avant la réponse) ne compte pas deux fois.
  const restees = await page.evaluate((ms) => {
    type File = { ajouter: (debut: number, minutes: number, domaine: string) => boolean; envoyer: () => Promise<number>; lire: () => unknown[] };
    const file = (window as unknown as { jarvisSeancesEnAttente: File }).jarvisSeancesEnAttente;
    file.ajouter(ms, 25, "pilote");
    return file.envoyer().then(() => file.lire().length);
  }, debut.getTime());
  expect(restees).toBe(0);
  expect(await seancesDuJour()).toHaveLength(1);

  // Nouvelle séance annulée : deux touches, rien n'est gardé.
  await minuteur.getByRole("button", { name: "Nouvelle séance" }).click();
  await minuteur.getByRole("button", { name: "Annuler" }).click();
  await minuteur.getByRole("button", { name: "Confirmer l'annulation" }).click();
  await expect(minuteur.getByRole("button", { name: "Commencer" })).toBeVisible();

  // Plus de séance en cours : la page rend la main à Jarvis.
  await page.getByRole("button", { name: "Réessayer maintenant" }).click();
  await expect(page).toHaveURL(/127\.0\.0\.1:\d+\/$/);
});

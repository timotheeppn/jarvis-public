import type { Page } from "@playwright/test";

import { expect, preparerSante, test } from "./outils";

import { PAGES } from "../lib/pages";

/**
 * Contrôles d'écran, page par page et appareil par appareil (ordinateur, iPhone 17, iPad Air 13"
 * en portrait et en paysage) :
 * 1. rien ne déborde à l'horizontale ;
 * 2. sur écran tactile, les champs font au moins 16 px (sinon Safari iOS zoome à la saisie) ;
 * 3. sur écran tactile, les cibles font au moins 44 × 44 px (Apple HIG) ;
 * et, hors CI (personne ne les y regarde), une capture par page dans test-results/ecrans/<appareil>/.
 */

test.beforeAll(() => preparerSante()); // la page Santé avec ses mesures importées

const CIBLE_MIN = 44;
const POLICE_MIN = 16;
// Contrôles 2 et 3 bloquants. Passer à false les rend indicatifs (annotations du rapport), le
// temps d'une refonte.
const TACTILE_BLOQUANT = true;

// Éléments volontairement plus petits que 44 px, avec la raison.
const EXCEPTIONS = [
  "a.sr-only", // « Aller au contenu » : invisible tant qu'il n'a pas le focus clavier
];

type Defaut = { quoi: string; taille: string };

async function cibles(page: Page): Promise<Defaut[]> {
  return page.evaluate(
    ({ min, exceptions }) => {
      const defauts: { quoi: string; taille: string }[] = [];
      const els = document.querySelectorAll<HTMLElement>("main button, main a[href], main select, main input:not([type=hidden]), main textarea, main [role=radio], body > button, nav button, nav a[href]");
      const vus = new Set<HTMLElement>();
      for (const el of els) {
        if (vus.has(el)) continue;
        vus.add(el);
        if (exceptions.some((s) => el.matches(s))) continue;
        if (el.closest("[inert], dialog:not([open])")) continue;
        // Case à cocher avec une étiquette (parente ou liée par htmlFor) : on touche l'étiquette entière.
        const cible = el.matches("input[type=checkbox], input[type=radio]") ? ((el as HTMLInputElement).labels?.[0] ?? el) : el;
        const r = cible.getBoundingClientRect();
        const style = getComputedStyle(el);
        if (r.width === 0 || r.height === 0 || style.visibility === "hidden") continue;
        // Un lien dans du texte courant est exempté par le WCAG (2.5.8) : on ne vérifie que les contrôles isolés.
        if (el.tagName === "A" && style.display === "inline") continue;
        if (r.width < min || r.height < min) {
          const nom = (el.getAttribute("aria-label") ?? el.textContent ?? "").trim().replace(/\s+/g, " ").slice(0, 40);
          defauts.push({ quoi: `${el.tagName.toLowerCase()} « ${nom} »`, taille: `${Math.round(r.width)}×${Math.round(r.height)}` });
        }
      }
      return defauts;
    },
    { min: CIBLE_MIN, exceptions: EXCEPTIONS },
  );
}

async function polices(page: Page): Promise<Defaut[]> {
  return page.evaluate((min) => {
    const defauts: { quoi: string; taille: string }[] = [];
    for (const el of document.querySelectorAll<HTMLElement>("input:not([type=hidden]):not([type=checkbox]):not([type=radio]), select, textarea")) {
      const taille = parseFloat(getComputedStyle(el).fontSize);
      if (el.getBoundingClientRect().width > 0 && taille < min) {
        const nom = el.getAttribute("aria-label") ?? el.id ?? el.getAttribute("placeholder") ?? "";
        defauts.push({ quoi: `${el.tagName.toLowerCase()} « ${nom} »`, taille: `${taille}px` });
      }
    }
    return defauts;
  }, POLICE_MIN);
}

for (const p of [...PAGES, { slug: "menu", titre: "Menu" }]) {
  const chemin = `/${p.slug}`;
  test(`écran ${p.titre} (${chemin})`, async ({ page, isMobile }, info) => {
    await page.goto(chemin);
    await expect(page.locator("h1").first()).toBeVisible();
    // Laisser les polices et le canvas se poser avant de mesurer.
    await page.evaluate(() => document.fonts.ready);

    // La page coupe ce qui dépasse (overflow-x: clip, pour la nébuleuse) : la largeur de défilement
    // ne voit donc rien. On cherche les éléments dont le bord droit sort de l'écran, hors canvas et
    // hors listes et bande de notifications (.defile) qui défilent volontairement à l'horizontale.
    const largeur = page.viewportSize()!.width;
    const debordent = await page.evaluate((largeur) => {
      const defile = (el: Element) => {
        for (let p = el.parentElement; p; p = p.parentElement) if (["auto", "scroll"].includes(getComputedStyle(p).overflowX)) return true;
        return false;
      };
      const out: string[] = [];
      for (const el of document.querySelectorAll("main *")) {
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.right <= largeur + 1 || el.closest("canvas, .defile") || defile(el)) continue;
        out.push(`${el.tagName.toLowerCase()}.${String((el as HTMLElement).className).slice(0, 50)} (${Math.round(r.right)} px)`);
      }
      return out.slice(0, 5);
    }, largeur);
    expect.soft(debordent, `éléments qui sortent de l'écran (${largeur} px)`).toEqual([]);

    if (isMobile) {
      const controles: [string, Defaut[]][] = [
        ["champs sous 16 px (zoom de Safari à la saisie)", await polices(page)],
        ["cibles tactiles sous 44 × 44 px", await cibles(page)],
      ];
      for (const [titre, defauts] of controles) {
        if (TACTILE_BLOQUANT) expect.soft(defauts, titre).toEqual([]);
        else if (defauts.length) info.annotations.push({ type: titre, description: defauts.map((d) => `${d.quoi} ${d.taille}`).join(" ; ") });
      }
    }

    if (process.env.CI) return;
    // Captures en dernier : la capture pleine page de Chromium redéfinit l'émulation de l'appareil
    // (le navigateur perd « pointer: coarse »), ce qui fausserait les mesures. Le premier écran est
    // donc fidèle ; la page complète peut montrer les styles « souris » sur iPhone et iPad en local.
    const dossier = `${info.project.outputDir}/ecrans/${info.project.name}`;
    const nom = p.slug || "aujourdhui";
    await page.screenshot({ path: `${dossier}/${nom}.png` });
    await page.screenshot({ path: `${dossier}/${nom}-complet.png`, fullPage: true });
  });
}

test("mode app : manifeste, icônes et réglages Apple", async ({ page, request }) => {
  const manifeste = await (await request.get("/manifest.webmanifest")).json();
  expect(manifeste).toMatchObject({ display: "standalone", start_url: "/" });
  for (const icone of manifeste.icons as { src: string }[]) {
    expect((await request.get(icone.src)).status(), icone.src).toBe(200);
  }
  await page.goto("/");
  await expect(page.locator('link[rel="manifest"]')).toHaveAttribute("href", "/manifest.webmanifest");
  await expect(page.locator('meta[name="mobile-web-app-capable"], meta[name="apple-mobile-web-app-capable"]').first()).toHaveAttribute("content", "yes");
  await expect(page.locator('link[rel="apple-touch-icon"]')).toHaveCount(1);
});

test("barre d'onglets : sur téléphone et tablette en portrait, mène aux pages et au menu en cartes", async ({ page, isMobile }) => {
  await page.goto("/");
  const barre = page.getByRole("navigation", { name: "Navigation principale" });
  // Mise en page téléphone : écran étroit, ou écran tactile tenu en portrait (iPad debout).
  const { width, height } = page.viewportSize()!;
  if (width >= 768 && !(isMobile && height > width)) {
    await expect(barre).toBeHidden();
    await expect(page.getByRole("button", { name: "Ouvrir le menu (Ctrl+K)" })).toBeVisible();
    return;
  }
  await expect(page.getByRole("button", { name: "Ouvrir le menu (Ctrl+K)" })).toBeHidden();
  await expect(barre.getByRole("link", { name: "Jarvis" })).toHaveAttribute("aria-current", "page");
  await expect(barre.getByRole("link")).toHaveCount(3);
  await barre.getByRole("link", { name: "Concentration" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Concentration" })).toBeVisible();
  await expect(barre.getByRole("link", { name: "Concentration" })).toHaveAttribute("aria-current", "page");
  await barre.getByRole("link", { name: "Menu" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Menu" })).toBeVisible();
  // Toutes les pages sans onglet en bas ont leur carte.
  const cartes = page.getByRole("navigation", { name: "Toutes les pages" });
  await expect(cartes.getByRole("link")).toHaveCount(PAGES.filter((p) => !p.onglet).length);
  // La barre ne cache pas le bas de la page : le dernier élément reste atteignable au-dessus d'elle.
  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  const finContenu = await page.evaluate(() => document.getElementById("contenu")!.lastElementChild!.getBoundingClientRect().bottom);
  expect(finContenu).toBeLessThanOrEqual((await barre.boundingBox())!.y);

  await cartes.getByRole("link", { name: /^Note du jour/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Note du jour" })).toBeVisible();
});

test("accueil : aucun bloc n'en chevauche un autre", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  const chevauchements = await page.evaluate(() => {
    const blocs = [...document.querySelectorAll<HTMLElement>("main section.verre")].map((el) => ({ nom: el.getAttribute("aria-label") ?? el.textContent!.trim().slice(0, 20), r: el.getBoundingClientRect() }));
    const out: string[] = [];
    for (let i = 0; i < blocs.length; i++)
      for (let j = i + 1; j < blocs.length; j++) {
        const [a, b] = [blocs[i].r, blocs[j].r];
        const l = Math.min(a.right, b.right) - Math.max(a.left, b.left);
        const h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        if (l > 1 && h > 1) out.push(`${blocs[i].nom} / ${blocs[j].nom}`);
      }
    return out;
  });
  expect(chevauchements).toEqual([]);
});

for (const accueil of ["cartes", "tableau"]) test(`accueil « ${accueil} » : cibles, champs, largeur et cartes entières`, async ({ page, context, isMobile, baseURL }) => {
  await context.addCookies([{ name: "jarvis_accueil", value: accueil, url: baseURL! }]);
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Parler à Jarvis" })).toBeVisible();
  // Aucune carte ne coupe son contenu (le lien étiré et les ombres n'en font pas partie).
  const coupees = await page.evaluate(() => [...document.querySelectorAll<HTMLElement>(".carte-onglet")].filter((c) => c.offsetParent && (c.scrollHeight > c.clientHeight + 1 || c.scrollWidth > c.clientWidth + 1)).map((c) => c.dataset.onglet));
  expect.soft(coupees, "cartes coupées").toEqual([]);
  await page.evaluate(() => document.fonts.ready);
  const largeur = page.viewportSize()!.width;
  const debordent = await page.evaluate(
    (largeur) =>
      [...document.querySelectorAll(".deux-vues-haut *")]
        .filter((el) => {
          const r = el.getBoundingClientRect();
          return r.width > 0 && r.right > largeur + 1 && !el.closest("canvas, .liste-carte") && !el.parentElement!.closest(".barre-choix"); // barre qui défile exprès, lignes en trop masquées par la carte
        })
        .map((el) => el.tagName)
        .slice(0, 5),
    largeur,
  );
  expect.soft(debordent, `éléments qui sortent de l'écran (${largeur} px)`).toEqual([]);
  if (isMobile) {
    for (const [titre, defauts] of [
      ["champs sous 16 px", await polices(page)],
      ["cibles tactiles sous 44 × 44 px", await cibles(page)],
    ] as [string, Defaut[]][]) {
      if (TACTILE_BLOQUANT) expect.soft(defauts, titre).toEqual([]);
    }
  }
});

// La brume de la nébuleuse déborde de son cercle : elle ne doit jamais rallonger la page
// (barre de défilement de 22 px en 1920×1080 avant la correction).
test("accueil sur grand écran : tient pile dans l'écran, sans barre de défilement", async ({ page, context, isMobile, baseURL }) => {
  test.skip(isMobile, "sur téléphone et tablette, l'accueil défile normalement");
  for (const visuel of ["jarvis", "cartes", "tableau"]) {
    await context.addCookies([{ name: "jarvis_accueil", value: visuel, url: baseURL! }]);
    for (const [width, height] of [[1920, 1080], [1536, 864]]) {
      await page.setViewportSize({ width, height });
      await page.goto("/");
      const depasse = await page.evaluate(() => document.scrollingElement!.scrollHeight - innerHeight);
      expect.soft(depasse, `${visuel} ${width}×${height}`).toBeLessThanOrEqual(0);
    }
  }
});

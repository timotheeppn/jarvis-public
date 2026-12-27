import { expect, test } from "./outils";

import { PAGES } from "../lib/pages";

/** Cas limites d'affichage : très petit téléphone, téléphone couché, mots plus longs que l'écran. */

const ORIGINE = "http://127.0.0.1:8540";
const LONG = `${"Anticonstitutionnellement".repeat(4)} et la suite d'un titre très long`;

test("petit écran et mots très longs : rien ne sort de l'écran", async ({ page, request }) => {
  test.setTimeout(90_000);
  const api = async (methode: "post" | "patch" | "delete", chemin: string, data?: object) => {
    const r = await request[methode](`${ORIGINE}/api/jarvis${chemin}`, { headers: { Origin: ORIGINE }, data });
    expect(r.ok(), `${methode} ${chemin}`).toBe(true);
    return methode === "delete" ? null : r.json();
  };
  const objectif = await api("post", "/objectifs", { titre: LONG, domaine: "ecole", date_cible: "2028-02-29" });
  const ecole = await api("post", "/ecole/travaux", { genre: "devoir", titre: LONG, date_echeance: "2028-02-29" });
  const travail = ecole.devoirs.find((t: { titre: string }) => t.titre === LONG);
  const tache = await api("post", "/taches", { titre: LONG });
  try {
    await page.setViewportSize({ width: 320, height: 568 });
    for (const p of PAGES) {
      await page.goto(`/${p.slug}`);
      await expect(page.locator("h1").first()).toBeVisible();
      const sortent = await page.evaluate(() => {
        const defile = (el: Element | null): boolean => !!el && (["auto", "scroll"].includes(getComputedStyle(el).overflowX) || defile(el.parentElement));
        return [...document.querySelectorAll<HTMLElement>("main *")]
          .filter((el) => el.getBoundingClientRect().width > 0 && el.getBoundingClientRect().right > innerWidth + 1 && !el.closest("canvas, .defile, .liste-carte") && !defile(el.parentElement))
          .map((el) => `${el.tagName.toLowerCase()} « ${(el.textContent ?? "").slice(0, 30)} »`)
          .slice(0, 5);
      });
      expect.soft(sortent, `/${p.slug} à 320 px`).toEqual([]);
    }
  } finally {
    await api("patch", `/objectifs/${objectif.id}`, { statut: "abandonne" });
    await api("delete", `/ecole/travaux/${travail.id}`);
    await api("delete", `/taches/${tache.id}`);
  }
});

test("téléphone couché : les deux boutons de menu ne se chevauchent pas", async ({ page }) => {
  await page.setViewportSize({ width: 874, height: 402 });
  for (const chemin of ["/objectifs", "/concentration", "/bilan"]) {
    await page.goto(chemin);
    const palette = (await page.getByRole("button", { name: "Ouvrir le menu (Ctrl+K)" }).boundingBox())!;
    const retour = (await page.getByRole("link", { name: "Retour au menu" }).boundingBox())!;
    expect(retour.y, chemin).toBeGreaterThanOrEqual(palette.y + palette.height);
  }
});

test("météo de l'accueil : lignes entières, sans pousser le reste, rien sans réglage", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("list", { name: "Météo du jour" })).toHaveCount(0);
  const jour = (ciel: string, pluie_pct: number | null) => [{ date: "2028-02-29", ciel, min: -12, max: -10, pluie_pct }];
  await page.route("**/api/jarvis/meteo", (r) =>
    r.fulfill({ json: { villes: [{ ville: "Saint-Remy-en-Bouzemont-Saint-Genest-et-Isson", jours: jour("pluie verglaçante", 100) }, { ville: "Lyon", jours: jour("soleil", 10) }] } }),
  );
  for (const [width, height] of [[320, 568], [402, 874], [1024, 1366], [1366, 1024]]) {
    await page.setViewportSize({ width, height });
    await page.goto("/");
    const meteo = page.getByRole("list", { name: "Météo du jour" });
    await expect(meteo.getByRole("listitem")).toHaveText([/-12\/-10 °C\s*pluie verglaçante 100 %$/, /soleil$/]); // un risque faible n'est pas écrit
    const { x, width: l } = (await meteo.boundingBox())!;
    expect(x, `${width} px`).toBeGreaterThanOrEqual(0);
    expect(x + l, `${width} px`).toBeLessThanOrEqual(width);
  }
});

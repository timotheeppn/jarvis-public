import AxeBuilder from "@axe-core/playwright";

import { expect, preparerSante, test } from "./outils";

import { PAGES } from "../lib/pages";

/**
 * Accessibilité, page par page, avec axe-core (Deque) : les règles automatiques des WCAG 2.2
 * niveaux A et AA (contrastes, noms des boutons et des champs, titres, rôles ARIA…), en mode
 * clair et en mode sombre. Une règle enfreinte fait échouer le test, avec la liste des éléments.
 * axe ne voit qu'une partie des WCAG (environ la moitié) : le reste se relit à la main.
 */

test.beforeAll(() => preparerSante()); // la page Santé avec ses mesures importées

const REGLES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];
const CHEMINS = ["/", ...PAGES.map((p) => `/${p.slug}`)];

for (const mode of ["clair", "sombre"] as const) {
  test(`accessibilité WCAG 2.2 AA, mode ${mode}`, async ({ page }) => {
    await page.addInitScript((m) => localStorage.setItem("jarvis:mode", m), mode);
    const defauts: string[] = [];
    for (const chemin of CHEMINS) {
      await page.goto(chemin);
      await page.locator("html[data-pret]").waitFor();
      const { violations } = await new AxeBuilder({ page }).withTags(REGLES).analyze();
      for (const v of violations) {
        const ou = v.nodes.slice(0, 3).map((n) => n.target.join(" ")).join(" | ");
        defauts.push(`${chemin} · ${v.id} (${v.impact}) : ${v.help} → ${ou}`);
      }
    }
    expect(defauts, defauts.join("\n")).toEqual([]);
  });
}

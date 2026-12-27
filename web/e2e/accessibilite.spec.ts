import AxeBuilder from "@axe-core/playwright";

import { expect, preparerSante, test } from "./outils";

import { ACCUEILS, COOKIE_ACCUEIL } from "../lib/accueil";
import { PAGES } from "../lib/pages";

/**
 * Accessibilité, page par page, avec axe-core (Deque) : les règles automatiques des WCAG 2.2
 * niveaux A et AA (contrastes, noms des boutons et des champs, titres, rôles ARIA…), en mode
 * clair et en mode sombre. Une règle enfreinte fait échouer le test, avec la liste des éléments.
 * axe ne voit qu'une partie des WCAG (environ la moitié) : le reste se relit à la main.
 */

test.beforeAll(() => preparerSante()); // la page Santé avec ses mesures importées

const REGLES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];
// Les trois accueils au choix (cookie), puis toutes les pages, le menu du téléphone et le mois d'Objectifs.
const CHEMINS = [...ACCUEILS.map((a) => ({ chemin: "/", accueil: a.cle })), ...[...PAGES.filter((p) => p.slug), { slug: "menu" }, { slug: "objectifs?vue=mois" }].map((p) => ({ chemin: `/${p.slug}`, accueil: "jarvis" }))];

test.describe.configure({ mode: "parallel" }); // clair et sombre, chacun dans un couloir

for (const mode of ["clair", "sombre"] as const) {
  test(`accessibilité WCAG 2.2 AA, mode ${mode}`, async ({ page, baseURL }) => {
    test.setTimeout(120_000); // toutes les pages dans un seul test
    await page.addInitScript((m) => localStorage.setItem("jarvis:mode", m), mode);
    const defauts: string[] = [];
    for (const { chemin, accueil } of CHEMINS) {
      await page.context().addCookies([{ name: COOKIE_ACCUEIL, value: accueil, url: baseURL! }]);
      await page.goto(chemin);
      await page.locator("html[data-pret]").waitFor();
      const { violations } = await new AxeBuilder({ page }).withTags(REGLES).analyze();
      for (const v of violations) {
        const ou = v.nodes.slice(0, 3).map((n) => n.target.join(" ")).join(" | ");
        defauts.push(`${chemin} (${accueil}) · ${v.id} (${v.impact}) : ${v.help} → ${ou}`);
      }
    }
    expect(defauts, defauts.join("\n")).toEqual([]);
  });
}

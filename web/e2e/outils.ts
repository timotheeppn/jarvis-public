import { test as base } from "@playwright/test";

export { expect } from "@playwright/test";

/**
 * `test` de Playwright dont `page.goto` et `page.reload` attendent que React ait hydraté la page
 * (marqueur `<html data-pret>` posé par Transitions.tsx). Sans cela, WebKit tape parfois dans un
 * formulaire pas encore actif : la saisie est perdue, doublée, ou le formulaire part en natif.
 */
export const test = base.extend({
  page: async ({ page }, use) => {
    const pret = () => page.locator("html[data-pret]").waitFor({ state: "attached" });
    const goto = page.goto.bind(page);
    const reload = page.reload.bind(page);
    page.goto = async (...args) => {
      const r = await goto(...args);
      await pret();
      return r;
    };
    page.reload = async (...args) => {
      const r = await reload(...args);
      await pret();
      return r;
    };
    await use(page);
  },
});

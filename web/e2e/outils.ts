import { execFileSync } from "node:child_process";
import path from "node:path";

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

/**
 * Crée une pochette de révision dans la base e2e avec le vrai service Python (aucune API ne le
 * fait sans Claude) : cours d'exemple indexés, puis `pochettes.regrouper`. Mêmes réglages que
 * l'API de playwright.config.ts ; une pochette du même titre le même jour est remplacée.
 */
export function preparerPochette(titre: string, matiere = "AI38") {
  const script = [
    "import sys",
    "from src.database.connection import db_session",
    "from src.services import pochettes, savoirs",
    "savoirs.indexer()",
    "with db_session() as conn:",
    "    pochettes.regrouper(conn, sys.argv[1], sys.argv[2])",
  ].join("\n");
  execFileSync(process.env.PYTHON ?? "python", ["-c", script, titre, matiere], {
    cwd: path.resolve(__dirname, "../.."),
    env: {
      ...process.env,
      JARVIS_DB: "data/e2e/jarvis-e2e.db",
      JARVIS_SAVOIRS_DOSSIERS: "tests/fixtures/savoirs/Cours:tests/fixtures/savoirs/Ecole",
      JARVIS_OBSIDIAN: "data/e2e/obsidian",
      JARVIS_IA: "0",
      JARVIS_LOG_FILE: path.resolve(__dirname, "../../data/e2e/jarvis.log"),
    },
  });
}

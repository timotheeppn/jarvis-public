import { execFileSync } from "node:child_process";
import path from "node:path";

import { type Page, test as base } from "@playwright/test";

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
  python(script, titre, matiere);
}

/** Méthode proposée et demande d'évolution, que seul Claude crée d'habitude (mêmes services). */
export function preparerApprentissage(methode: string, demande: string) {
  const script = [
    "import datetime as dt, sys",
    "from src.database.connection import db_session",
    "from src.services import apprentissage as a",
    "jour = dt.date.today()",
    "with db_session() as conn:",
    "    a.proposer(conn, {'titre': sys.argv[1], 'quand': 'On parle de révision.', 'faire': 'Compte 45 minutes.'}, jour)",
    "    a.demander(conn, sys.argv[2], 'evolution', 'Exporter le bilan en PDF.', jour)",
  ].join("\n");
  python(script, methode, demande);
}

/** Règle proposée, que Jarvis tire d'habitude de 28 jours de sessions (src/services/habitudes.py). */
export function preparerRegle(cle: string, valeur: string) {
  const script = [
    "import sys",
    "from src.database.connection import db_session",
    "with db_session() as conn:",
    "    conn.execute(\"INSERT INTO regles_proposees (cle, valeur, raison, cree_le) VALUES (?, ?, 'Raison de test.', '2026-01-01')\", sys.argv[1:3])",
  ].join("\n");
  python(script, cle, valeur);
}

/** Données de l'app Santé inventées, écrites comme le fait l'import (aucune API ne les écrit). */
export function preparerSante() {
  const script = [
    "from src.database.connection import db_session",
    "from src.repositories import sante as depot",
    "from src.services.sante import MESURES",
    "jours = [f'{a}-{m:02d}-15' for a in (2029, 2030) for m in range(1, 13)]",
    "with db_session() as conn:",
    "    depot.ecrire_jours(conn, [",
    "        {'date': d, 'mesure': x.cle, 'valeur': (4000 if x.cle == 'pas' else 40) + (i % 12 if d < '2030' else 0),",
    "         'unite': x.unite, 'source': 'Apple Watch', 'export_le': 0}",
    "        for i, d in enumerate(jours) for x in MESURES.values()])",
  ].join("\n");
  python(script);
}

/** Lance un script Python sur la base e2e, avec les réglages de l'API de playwright.config.ts. */
function python(script: string, ...args: string[]) {
  execFileSync(process.env.PYTHON ?? "python", ["-c", script, ...args], {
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

/** Va à une page par le menu : la palette sur ordinateur, le menu en cartes (/menu) sur téléphone. */
export async function allerParLeMenu(page: Page, recherche: string, titre: string) {
  const menuTelephone = page.getByRole("navigation", { name: "Navigation principale" }).getByRole("link", { name: "Menu" });
  await page.getByRole("heading", { level: 1 }).first().waitFor();
  if (await menuTelephone.isVisible()) {
    await menuTelephone.click();
    await page.getByRole("navigation", { name: "Toutes les pages" }).getByRole("link", { name: new RegExp(`^${titre}`) }).click();
    return;
  }
  await page.getByRole("button", { name: /ouvrir le menu/i }).click();
  await page.getByRole("combobox", { name: "Aller à la page" }).fill(recherche);
  await page.keyboard.press("Enter");
}

/** Sur téléphone, les cartes des onglets sont sous la nébuleuse ; ailleurs, elles sont déjà là. */
export async function montrerOnglets(page: Page) {
  const bouton = page.getByRole("button", { name: "Mes onglets" });
  await page.getByRole("heading", { level: 1 }).first().waitFor();
  if (await bouton.isVisible()) await bouton.click();
}

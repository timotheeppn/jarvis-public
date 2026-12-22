import path from "node:path";

import { defineConfig, devices } from "@playwright/test";

// Lance l'API Python sur une base de test jetable, puis l'interface, et teste les parcours clés.
const PYTHON = process.env.PYTHON ?? "python";
const BASE_E2E = "data/e2e/jarvis-e2e.db"; // relatif à la racine du dépôt (cwd des serveurs)
const JETON = "jeton-e2e";
// Ports à part (8540/8541) et construction à part (.next-e2e) : les tests tournent pendant que
// le vrai Jarvis (8520/8521) et le Jarvis de dev (8530/8531) restent allumés.
const WEB = 8540;
const API = 8541;

// Appareils de Tim : iPhone 17 (402 × 874 points, @3x) et iPad Air 13" 2025 (1024 × 1366 points, @2x).
const IPHONE_17 = { ...devices["iPhone 15 Pro"], viewport: { width: 402, height: 874 }, screen: { width: 402, height: 874 }, deviceScaleFactor: 3 };
const ipad = (width: number, height: number) => ({
  ...devices["iPad Pro 11"],
  viewport: { width, height },
  screen: { width, height },
  deviceScaleFactor: 2,
  isMobile: true,
  hasTouch: true,
});
// WebKit (le moteur de Safari) en CI. En local, si Brave sert de navigateur (PW_CHROMIUM_PATH),
// les appareils tactiles passent aussi par Chromium : mêmes tailles d'écran, pas de WebKit à installer.
const MOTEUR_TACTILE = process.env.PW_CHROMIUM_PATH ? "chromium" : "webkit";
// Les parcours fonctionnels tournent sur ordinateur et iPhone ; les contrôles d'écran sur tous les appareils.
const ECRANS = /ecrans\.spec\.ts/;
// Journal des logs jetable, partagé par l'API et l'interface (chemin absolu : cwd différents).
const LOGS_E2E = path.resolve(__dirname, "..", "data/e2e/jarvis.log");

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "github" : "list",
  use: {
    baseURL: `http://127.0.0.1:${WEB}`,
    // Même fuseau que l'API (JARVIS_FUSEAU) : sinon « aujourd'hui » diffère autour de minuit en CI (UTC).
    timezoneId: "Europe/Paris",
    trace: "off",
    launchOptions: process.env.PW_CHROMIUM_PATH ? { executablePath: process.env.PW_CHROMIUM_PATH } : {},
  },
  projects: [
    { name: "ordinateur", use: { ...devices["Desktop Chrome"] } },
    { name: "iphone", use: { ...IPHONE_17, browserName: MOTEUR_TACTILE } },
    { name: "ipad-portrait", testMatch: ECRANS, use: { ...ipad(1024, 1366), browserName: MOTEUR_TACTILE } },
    { name: "ipad-paysage", testMatch: ECRANS, use: { ...ipad(1366, 1024), browserName: MOTEUR_TACTILE } },
  ],
  webServer: [
    {
      command: `rm -f ${BASE_E2E} ${BASE_E2E}-wal ${BASE_E2E}-shm ${LOGS_E2E}* && mkdir -p data/e2e && ${PYTHON} main.py init-db && ${PYTHON} -m uvicorn src.api.main:app --host 127.0.0.1 --port ${API}`,
      cwd: "..",
      url: `http://127.0.0.1:${API}/api/health`,
      env: { JARVIS_DB: BASE_E2E, JARVIS_API_TOKEN: JETON, JARVIS_SAUVEGARDES: "data/e2e/sauvegardes", JARVIS_REVISIONS: "data/e2e/revisions", JARVIS_EDT: "data/e2e/edt", JARVIS_OBSIDIAN: "data/e2e/obsidian", JARVIS_SAVOIRS_DOSSIERS: "tests/fixtures/savoirs/Cours:tests/fixtures/savoirs/Ecole", JARVIS_IA: "0", JARVIS_DICTEE: "0", JARVIS_LOG_FILE: LOGS_E2E },
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      command: `npx next build && npx next start -H 127.0.0.1 -p ${WEB}`,
      url: `http://127.0.0.1:${WEB}`,
      env: {
        NEXT_DIST_DIR: ".next-e2e",
        // Le rendu serveur calcule aussi « aujourd'hui » : même fuseau que le navigateur et l'API,
        // sinon entre minuit et 1 h (CI en UTC) la page et le navigateur ne sont pas le même jour.
        TZ: "Europe/Paris",
        JARVIS_API_URL: `http://127.0.0.1:${API}`,
        JARVIS_API_TOKEN: JETON,
        JARVIS_HOTES: `127.0.0.1:${WEB},localhost:${WEB}`,
        JARVIS_LOG_FILE: LOGS_E2E,
      },
      reuseExistingServer: false,
      timeout: 180_000,
    },
  ],
});

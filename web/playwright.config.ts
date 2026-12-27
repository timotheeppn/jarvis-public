import { defineConfig, devices, type PlaywrightTestConfig } from "@playwright/test";

import { couloir, COULOIRS } from "./e2e/couloirs";

// Pour chaque couloir (e2e/couloirs.ts) : l'API Python sur une base jetable, puis l'interface.
const PYTHON = process.env.PYTHON ?? "python";
type TestConfigWebServer = Extract<PlaywrightTestConfig["webServer"], { command: string }>;
const JETON = "jeton-e2e";
const construire = "npx next build && "; // une fois, dans .next-e2e, partagé par tous les couloirs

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
export default defineConfig({
  testDir: "./e2e",
  // Un fichier reste entier et dans l'ordre dans son couloir ; les fichiers se répartissent.
  fullyParallel: false,
  workers: COULOIRS,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "github" : "list",
  use: {
    // `baseURL` : posée par e2e/outils.ts, selon le couloir du test.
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
  // Démarrés l'un après l'autre, dans l'ordre : l'interface est construite avant les couloirs suivants.
  webServer: Array.from({ length: COULOIRS }, (_, i): TestConfigWebServer[] => {
    const { web, api, dossier, env } = couloir(i);
    return [
      {
        command: `rm -rf "${dossier}" && mkdir -p "${dossier}" && ${PYTHON} main.py init-db && ${PYTHON} -m uvicorn src.api.main:app --host 127.0.0.1 --port ${new URL(api).port}`,
        cwd: "..",
        url: `${api}/api/health`,
        env: { ...env, JARVIS_API_TOKEN: JETON },
        reuseExistingServer: false,
        timeout: 60_000,
      },
      {
        command: `${i === 0 ? construire : ""}npx next start -H 127.0.0.1 -p ${new URL(web).port}`,
        url: web,
        env: {
          NEXT_DIST_DIR: ".next-e2e",
          // Le rendu serveur calcule aussi « aujourd'hui » : même fuseau que le navigateur et l'API,
          // sinon entre minuit et 1 h (CI en UTC) la page et le navigateur ne sont pas le même jour.
          TZ: "Europe/Paris",
          JARVIS_API_URL: api,
          JARVIS_API_TOKEN: JETON,
          JARVIS_HOTES: `${new URL(web).host},localhost:${new URL(web).port}`,
          JARVIS_LOG_FILE: env.JARVIS_LOG_FILE,
        },
        reuseExistingServer: false,
        timeout: 180_000,
      },
    ];
  }).flat(),
});

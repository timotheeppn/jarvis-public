import config from "./playwright.config";

// Captures d'écran des README : `npx playwright test -c playwright.captures.config.ts`.
// Même API et base jetable que les e2e, avec un prénom et des données factices
// (aucune donnée personnelle) ; cours factices de captures/savoirs. Images écrites dans
// docs/images/ (docs/images/release/ pour les pages de la release).
const [api, web] = config.webServer as { env: Record<string, string> }[];
const demo = { JARVIS_PRENOM: "Alex", JARVIS_PAGES_MASQUEES: "pilote,projet-perso" };
api.env = { ...api.env, ...demo, JARVIS_SAVOIRS_DOSSIERS: "web/captures/savoirs" };
web.env = { ...web.env, ...demo };

export default { ...config, testDir: "./captures", projects: config.projects!.slice(0, 2), retries: 0, workers: 1, webServer: [api, web] };

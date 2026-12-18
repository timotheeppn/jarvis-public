import config from "./playwright.config";

// Captures d'écran des README : `npx playwright test -c playwright.captures.config.ts`.
// Même API et base jetable que les e2e, avec un prénom et des données factices
// (aucune donnée personnelle). Images écrites dans docs/images/.
const [api, web] = config.webServer as { env: Record<string, string> }[];
api.env = { ...api.env, JARVIS_PRENOM: "Alex", JARVIS_PAGES_MASQUEES: "pilote,finances,projet-perso" };
web.env = { ...web.env, JARVIS_PRENOM: "Alex", JARVIS_PAGES_MASQUEES: "pilote,finances,projet-perso" };

export default { ...config, testDir: "./captures", projects: config.projects!.slice(0, 2), retries: 0 };

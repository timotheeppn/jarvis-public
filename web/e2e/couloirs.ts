import path from "node:path";

/**
 * Les tests tournent dans plusieurs couloirs à la fois. Chaque couloir a sa propre API, sa propre
 * interface et sa propre base jetable : deux tests simultanés ne voient jamais les données l'un de
 * l'autre. Un test connaît son couloir par `test.info().parallelIndex`.
 */
export const COULOIRS = Number(process.env.E2E_COULOIRS ?? 4);

const RACINE = path.resolve(__dirname, "../..");

export function couloir(i: number) {
  const dossier = `data/e2e/${i}`; // relatif à la racine du dépôt (cwd de l'API)
  return {
    // 8540/8541, 8542/8543… : à part du vrai Jarvis (8520/8521) et de celui de dev (8530/8531).
    web: `http://127.0.0.1:${8540 + 2 * i}`,
    api: `http://127.0.0.1:${8541 + 2 * i}`,
    dossier: path.join(RACINE, dossier),
    // Réglages communs à l'API et aux scripts Python qui préparent des données (outils.ts).
    env: {
      JARVIS_DB: `${dossier}/jarvis-e2e.db`,
      JARVIS_SAUVEGARDES: `${dossier}/sauvegardes`,
      JARVIS_REVISIONS: `${dossier}/revisions`,
      JARVIS_EDT: `${dossier}/edt`,
      JARVIS_OBSIDIAN: `${dossier}/obsidian`,
      JARVIS_SAVOIRS_DOSSIERS: "tests/fixtures/savoirs/Cours:tests/fixtures/savoirs/Ecole",
      JARVIS_IA: "0",
      JARVIS_DICTEE: "0",
      JARVIS_LOG_FILE: path.join(RACINE, dossier, "jarvis.log"), // partagé avec l'interface (cwd différents)
    },
  };
}

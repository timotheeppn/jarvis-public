import "server-only";

/**
 * Appels à l'API Python depuis les composants serveur (pages), jamais depuis le navigateur :
 * `import "server-only"` fait échouer la compilation si ce module était importé côté client,
 * ce qui garantit que le jeton ne part pas dans le bundle JavaScript.
 */
import { cache } from "react";

import { noter } from "@/lib/journal";

const BASE = process.env.JARVIS_API_URL ?? "http://127.0.0.1:8521";

/** API injoignable ou en erreur : les pages affichent alors `ApiAbsente` au lieu de planter. */
export class ApiIndisponible extends Error {}

/**
 * GET (ou autre) sur `/api/v1/<chemin>` avec le jeton, sans cache (`no-store`) : chaque page
 * affiche l'état réel de la base, jamais une version mise en cache par Next.
 *
 * @throws ApiIndisponible si le réseau échoue ou si l'API répond autre chose que 2xx.
 */
export async function apiJarvis<T>(chemin: string, init: RequestInit = {}): Promise<T> {
  let reponse: Response;
  try {
    reponse = await fetch(`${BASE}/api/v1/${chemin}`, {
      ...init,
      cache: "no-store",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${process.env.JARVIS_API_TOKEN ?? ""}`,
        ...init.headers,
      },
    });
  } catch {
    await noter("ERROR", "pages", `GET /api/v1/${chemin.split("?")[0]} : l'API ne répond pas sur ${BASE}`);
    throw new ApiIndisponible(`L'API Jarvis ne répond pas sur ${BASE}.`);
  }
  if (!reponse.ok) {
    await noter("ERROR", "pages", `GET /api/v1/${chemin.split("?")[0]} : l'API a répondu ${reponse.status}`);
    throw new ApiIndisponible(`L'API Jarvis a répondu ${reponse.status}.`);
  }
  return (await reponse.json()) as T;
}

/**
 * Pages cachées des menus, des onglets et des cartes (`JARVIS_PAGES_MASQUEES` dans secrets.env,
 * choisies à l'onboarding). Une seule lecture par requête (`cache`) ; API absente : aucune.
 */
export const pagesMasquees = cache(
  async (): Promise<string[]> =>
    apiJarvis<{ pages_masquees?: string[] }>("config")
      .then((c) => c.pages_masquees ?? [])
      .catch(() => []),
);

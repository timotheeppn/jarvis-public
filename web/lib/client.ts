/**
 * Appels à l'API depuis le navigateur, via le relais Next (`/api/jarvis/…`) qui ajoute le jeton.
 * Les erreurs sont converties en `ErreurApi` dont le message est affichable tel quel.
 */
/** Erreur montrée à l'utilisateur : message de l'API (422/404/409) ou message générique. */
export class ErreurApi extends Error {}

/**
 * Appel JSON au relais.
 * - 422 avec un message texte de l'API : message repris tel quel (il est écrit pour l'utilisateur) ;
 * - 422 de validation Pydantic (liste d'erreurs techniques) : message générique, pour ne pas
 *   afficher de jargon ;
 * - réseau coupé : « Rien n'a été enregistré », pour que l'utilisateur sache qu'il doit réessayer.
 */
export async function appel<T>(chemin: string, init: RequestInit = {}): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`/api/jarvis/${chemin}`, init);
  } catch {
    throw new ErreurApi("L'API ne répond pas. Rien n'a été enregistré.");
  }
  const corps = (await r.json().catch(() => ({}))) as { detail?: unknown };
  if (!r.ok) {
    const detail = corps.detail;
    throw new ErreurApi(
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? "Une valeur n'est pas valide. Vérifie le formulaire."
          : `Erreur ${r.status}.`,
    );
  }
  return corps as T;
}

/** Écriture (POST/PUT/PATCH/DELETE) avec un corps JSON facultatif. */
export const envoyer = <T,>(chemin: string, methode: string, donnees?: unknown) =>
  appel<T>(chemin, { method: methode, body: donnees === undefined ? undefined : JSON.stringify(donnees) });

/**
 * Hôtes autorisés à servir Jarvis (en-tête `Host`) et origines autorisées pour les écritures.
 *
 * Pourquoi : Jarvis écoute sur 127.0.0.1, mais un site web ouvert dans le même navigateur peut
 * quand même viser http://127.0.0.1:8520 :
 * - en POST « simple » (sans pré-vérification CORS), il modifierait les données via le relais,
 *   qui ajoute le jeton tout seul (CSRF) ;
 * - par « DNS rebinding » (un nom qui pointe soudain vers 127.0.0.1), il lirait les pages.
 * D'où : `Host` doit être un hôte local connu, et toute écriture doit venir de la même origine.
 * Réf. : OWASP CSRF Prevention Cheat Sheet (vérification de l'origine) et OWASP ASVS V4/V13.
 *
 * `JARVIS_HOTES` (facultatif) : liste séparée par des virgules, lue au démarrage du serveur
 * (un redémarrage suffit, pas besoin de reconstruire). Deux formes :
 * - « hôte:port » : accès direct, en http ou https sur ce port (ex. 127.0.0.1:8520) ;
 * - « hôte » sans port : accès en https sur le port 443, derrière un relais HTTPS
 *   (ex. `tailscale serve`, nom en .ts.net).
 */
const PAR_DEFAUT = "127.0.0.1:8520,localhost:8520";

/** « h:443 » et « h » désignent le même hôte https : on garde la forme sans port. */
const normaliser = (hote: string) => hote.trim().toLowerCase().replace(/:443$/, "");

export const lireHotes = (valeur: string | undefined) =>
  (valeur ?? PAR_DEFAUT).split(",").map(normaliser).filter(Boolean);

// Lecture dynamique (crochets) : empêche Next de figer la valeur au moment du build.
const ENV = "JARVIS_HOTES";
const HOTES_AUTORISES = lireHotes(process.env[ENV]);

export const hoteAutorise = (hote: string | null, hotes: string[] = HOTES_AUTORISES) =>
  hote !== null && hotes.includes(normaliser(hote));

/**
 * Origine d'une écriture : obligatoire et identique à un hôte autorisé.
 * https : toujours permis (port 443 implicite ou port explicite de la liste) ;
 * http : seulement avec un port explicite (accès local direct, outils locaux).
 */
export const origineAutorisee = (origine: string | null, hotes: string[] = HOTES_AUTORISES) => {
  if (origine === null) return false;
  let url: URL;
  try {
    url = new URL(origine);
  } catch {
    return false;
  }
  // Pas de chemin, d'identifiants, etc. (URL retire le port par défaut : « https://h:443 » = « https://h »).
  if (url.origin !== origine.toLowerCase().replace(/^(https:\/\/.+):443$/, "$1")) return false;
  if (url.protocol === "https:") return hotes.includes(url.host);
  if (url.protocol === "http:") return url.port !== "" && hotes.includes(url.host);
  return false;
};

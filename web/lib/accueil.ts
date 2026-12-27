/**
 * Visuel de l'accueil sur PC et iPad en paysage, choisi dans Personnalisation ou par Ctrl+K : « jarvis »
 * (la nébuleuse seule au centre, par défaut), « cartes » (la nébuleuse entourée des 6
 * mêmes domaines, en cartes) ou « tableau » (7 onglets en mosaïque, avec tâches et minuteur). Gardé dans un cookie
 * de ce navigateur, que la page d'accueil lit côté serveur : pas d'éclair de l'autre visuel au
 * chargement. Sur téléphone, « jarvis » et « cartes » donnent le même accueil : la nébuleuse, puis les
 * 6 cartes d'un geste vers le bas.
 */
export type Accueil = "jarvis" | "cartes" | "tableau";
export const COOKIE_ACCUEIL = "jarvis_accueil";
export const ACCUEILS: { cle: Accueil; nom: string; palette: string }[] = [
  { cle: "jarvis", nom: "Jarvis (nébuleuse)", palette: "Accueil Jarvis" },
  { cle: "cartes", nom: "Nébuleuse et cartes", palette: "Accueil nébuleuse et cartes" },
  { cle: "tableau", nom: "Tableau de bord", palette: "Accueil tableau de bord" },
];

export const lireAccueil = (valeur: string | undefined): Accueil => ACCUEILS.find((a) => a.cle === valeur)?.cle ?? "jarvis";

export function accueilActuel(): Accueil {
  return lireAccueil(document.cookie.split("; ").find((c) => c.startsWith(`${COOKIE_ACCUEIL}=`))?.split("=")[1]);
}

export function choisirAccueil(a: Accueil) {
  document.cookie = `${COOKIE_ACCUEIL}=${a}; path=/; max-age=31536000; SameSite=Lax`;
}

/** Les 6 domaines autour de la nébuleuse : les mêmes sur l'accueil d'origine, en cartes et sur téléphone. */
const DOMAINES = ["ecole", "sport", "concentration", "objectifs", "projet-perso", "journal"];
/** Pages qui ont leur carte en haut, du plus important au moins important. */
const PAGES_HAUT: Record<Accueil, string[]> = {
  jarvis: DOMAINES,
  cartes: DOMAINES,
  tableau: ["objectifs", "ecole", "pilote", "sport", "finances", "bilan", "concentration"],
};

/** Grandes cartes de la vue du bas : les pages qui n'ont pas de carte en haut. */
const AUTOUR = ["cours", "finances", "memoire", "bilan", "revue", "pilote", "systeme", "personnalisation"];
export const PAGES_BAS: Record<Accueil, string[]> = {
  jarvis: AUTOUR,
  cartes: AUTOUR,
  tableau: ["journal", "projet-perso", "cours", "revue", "memoire", "automatisations", "systeme", "personnalisation"],
};

/** Mise en page téléphone (variante `max-md:` de globals.css) : écran étroit, ou tactile en portrait. */
export const TELEPHONE = "(max-width: 47.99rem), (pointer: coarse) and (orientation: portrait)";

/** Vue de l'accueil où se trouve la carte d'une page, quand elle n'a pas été ouverte depuis l'accueil. */
export function vueDe(slug: string): "1" | "2" {
  const accueil = accueilActuel();
  if (matchMedia(TELEPHONE).matches) return accueil !== "tableau" && PAGES_HAUT[accueil].includes(slug) ? "2" : "1";
  return PAGES_BAS[accueil].includes(slug) ? "2" : "1";
}

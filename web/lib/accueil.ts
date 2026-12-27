import { PAGES } from "@/lib/pages";

/**
 * Visuel de l'accueil sur PC et iPad en paysage, choisi dans Personnalisation ou par Ctrl+K : « jarvis »
 * (la nébuleuse seule au centre, par défaut), « cartes » (la nébuleuse entourée des 7 onglets
 * principaux) ou « tableau » (les 7 onglets en mosaïque, avec tâches et minuteur). Gardé dans un cookie
 * de ce navigateur, que la page d'accueil lit côté serveur : pas d'éclair de l'autre visuel au
 * chargement. Sur téléphone, « jarvis » et « cartes » donnent le même accueil : la nébuleuse, puis les
 * onglets d'un geste vers le bas.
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

/** Les 7 onglets principaux, du plus important au moins important : ils ont une carte sur l'accueil. */
export const ONGLETS = ["agenda", "ecole", "pilote", "sport", "finances", "bilan", "concentration"];

/** Grandes cartes de la vue du bas : les pages qui n'ont pas de carte en haut. */
export const PAGES_BAS: Record<Accueil, string[]> = {
  jarvis: ["cours", "finances", "memoire", "bilan", "revue", "pilote", "systeme", "personnalisation"],
  cartes: ["journal", "objectifs", "projet-perso", "cours", "revue", "memoire", "systeme", "personnalisation"],
  tableau: ["journal", "objectifs", "projet-perso", "cours", "revue", "memoire", "systeme", "personnalisation"],
};

/** Mise en page téléphone (variante `max-md:` de globals.css) : écran étroit, ou tactile en portrait. */
export const TELEPHONE = "(max-width: 47.99rem), (pointer: coarse) and (orientation: portrait)";

/** Vue de l'accueil où se trouve la carte d'une page : 1 en haut, 2 en bas (bouton « Menu »). */
export function vueDe(slug: string): 1 | 2 {
  if (matchMedia(TELEPHONE).matches) return ONGLETS.includes(slug) && accueilActuel() !== "tableau" ? 2 : 1;
  if (accueilActuel() === "jarvis") return PAGES.find((p) => p.slug === slug)?.cote === "bas" ? 2 : 1;
  return ONGLETS.includes(slug) ? 1 : 2;
}

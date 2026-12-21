/**
 * Visuel de l'accueil, choisi dans Personnalisation ou par Ctrl+K : « jarvis » (la nébuleuse au centre,
 * par défaut) ou « tableau » (la journée en direct, dans l'esprit de la bande du ScreenPad). Gardé dans
 * un cookie de ce navigateur, que la page d'accueil lit côté serveur : pas d'éclair de l'autre
 * visuel au chargement.
 */
export type Accueil = "jarvis" | "tableau";
export const COOKIE_ACCUEIL = "jarvis_accueil";
export const ACCUEILS: { cle: Accueil; nom: string; palette: string }[] = [
  { cle: "jarvis", nom: "Jarvis (nébuleuse)", palette: "Accueil Jarvis" },
  { cle: "tableau", nom: "Tableau de bord", palette: "Accueil tableau de bord" },
];

export function accueilActuel(): Accueil {
  return document.cookie.split("; ").includes(`${COOKIE_ACCUEIL}=tableau`) ? "tableau" : "jarvis";
}

export function choisirAccueil(a: Accueil) {
  document.cookie = `${COOKIE_ACCUEIL}=${a}; path=/; max-age=31536000; SameSite=Lax`;
}

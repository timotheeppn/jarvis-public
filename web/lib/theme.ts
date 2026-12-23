/**
 * Apparence de Jarvis, en deux réglages indépendants, gardés dans ce navigateur (simple confort,
 * pas une donnée à synchroniser) :
 * - les couleurs : « lavande » par défaut ; « lavande » et « sauge » posent `data-theme` sur
 *   <html>, « ambre » n'en pose pas (ce sont les jetons de :root) ;
 * - le mode : clair par défaut, sombre ou automatique (comme l'appareil). Le mode réel est toujours posé
 *   dans `data-mode="clair|sombre"`, que globals.css utilise pour redéfinir les jetons.
 */
export type Theme = "ambre" | "sauge" | "lavande";
export type Mode = "auto" | "clair" | "sombre";
const CLE_THEME = "jarvis:theme";
const CLE_MODE = "jarvis:mode";
// Bande du ScreenPad (/ecran) : toujours lavande, claire ou sombre selon sa touche lune.
const CLE_NUIT_ECRAN = "jarvis:ecran-nuit";
export const THEMES: { cle: Theme; nom: string }[] = [
  { cle: "lavande", nom: "Graphite et lavande" },
  { cle: "ambre", nom: "Obsidienne et ambre" },
  { cle: "sauge", nom: "Obsidienne et sauge" },
];
export const MODES: { cle: Mode; nom: string; palette: string }[] = [
  {
    cle: "auto",
    nom: "Automatique (comme l'appareil)",
    palette: "Thème automatique",
  },
  { cle: "clair", nom: "Clair", palette: "Thème clair" },
  { cle: "sombre", nom: "Sombre", palette: "Thème sombre" },
];

/**
 * Script exécuté avant l'affichage (dans <head>) : évite un éclair de l'autre thème. Il garde
 * aussi la fonction `jarvisTheme` qui réapplique le choix, appelée quand on le change, quand
 * l'appareil passe en clair ou en sombre, et une fois la page lue (barre d'état de l'iPhone).
 */
export const SCRIPT_THEME = `(function(){var m=matchMedia("(prefers-color-scheme: light)");function p(){var d=document.documentElement,t=null,o=null;try{t=localStorage.getItem("${CLE_THEME}");o=localStorage.getItem("${CLE_MODE}");if(location.pathname==="/ecran"){t="lavande";o=localStorage.getItem("${CLE_NUIT_ECRAN}")==="1"?"sombre":"clair"}}catch(e){}if(t!=="ambre"&&t!=="sauge")t="lavande";if(t==="ambre")delete d.dataset.theme;else d.dataset.theme=t;var c=o==="auto"?m.matches:o!=="sombre";d.dataset.mode=c?"clair":"sombre";document.querySelectorAll('meta[name="theme-color"]').forEach(function(x){x.content=c?(t==="lavande"?"#fafafa":"#f7f5f2"):"#0e0e10"})}window.jarvisTheme=p;p();m.addEventListener("change",p);document.addEventListener("DOMContentLoaded",p)})()`;

declare global {
  interface Window {
    jarvisTheme?: () => void;
  }
}

function garder(cle: string, valeur: string) {
  try {
    localStorage.setItem(cle, valeur);
  } catch {
    /* choix non gardé (navigation privée) : rien ne change, faute de pouvoir le relire */
  }
  window.jarvisTheme?.();
}

export function themeActuel(): Theme {
  const t = document.documentElement.dataset.theme;
  return t === "sauge" || t === "lavande" ? t : "ambre";
}

export function modeActuel(): Mode {
  try {
    const m = localStorage.getItem(CLE_MODE);
    return m === "auto" || m === "sombre" ? m : "clair";
  } catch {
    return "clair";
  }
}

export const appliquerTheme = (theme: Theme) => garder(CLE_THEME, theme);
export const appliquerMode = (mode: Mode) => garder(CLE_MODE, mode);

/** Touche lune du ScreenPad : passe la bande en sombre ou la remet en clair ; vrai si sombre. */
export function basculerNuitEcran(): boolean {
  const nuit = document.documentElement.dataset.mode !== "sombre";
  garder(CLE_NUIT_ECRAN, nuit ? "1" : "0");
  return nuit;
}

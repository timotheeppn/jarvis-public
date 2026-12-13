// Ouvre la palette de navigation (Ctrl+K) depuis n'importe quel composant client.
export const EVENEMENT_PALETTE = "jarvis:palette";
export const ouvrirPalette = () => window.dispatchEvent(new Event(EVENEMENT_PALETTE));

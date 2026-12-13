/** Appareil d'où vient un texte (gardé avec la note du jour) : pc, téléphone ou tablette. */
export function appareil(): "pc" | "telephone" | "tablette" {
  if (typeof window === "undefined" || !window.matchMedia("(pointer: coarse)").matches) return "pc";
  return window.innerWidth < 768 ? "telephone" : "tablette";
}

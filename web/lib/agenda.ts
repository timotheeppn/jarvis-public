import type { Evenement } from "@/lib/types";

/** Le rendez-vous touche-t-il le jour `jour` (AAAA-MM-JJ) ? Un jour entier a sa fin exclue. */
export function touche(e: Evenement, jour: string): boolean {
  const debut = e.debut.slice(0, 10);
  const fin = e.fin.slice(0, 10);
  return e.journee ? debut <= jour && jour < fin : debut <= jour && jour <= fin;
}

/** « 14:00 – 15:00 », « Journée », ou « jusqu'à 10:00 » pour un rendez-vous commencé la veille. */
export function horaire(e: Evenement, jour: string): string {
  if (e.journee) return "Journée";
  const debut = e.debut.slice(0, 10) === jour ? e.debut.slice(11, 16) : null;
  const fin = e.fin.slice(0, 10) === jour ? e.fin.slice(11, 16) : null;
  if (debut && fin && fin !== debut) return `${debut} – ${fin}`;
  if (debut) return debut;
  return fin ? `jusqu'à ${fin}` : "Toute la journée";
}

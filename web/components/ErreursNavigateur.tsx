"use client";

import { useEffect } from "react";

const MAX_PAR_PAGE = 10; // une boucle d'erreurs n'inonde pas le journal

/**
 * Envoie au journal des logs les erreurs JavaScript non gérées de la page (et les promesses
 * rejetées sans `catch`). Seulement le message, le fichier, la ligne, la pile et le chemin de
 * la page : jamais le contenu des champs.
 */
export default function ErreursNavigateur() {
  useEffect(() => {
    let envoyees = 0;
    const deja = new Set<string>();
    const envoyer = (message: string, source?: string, ligne?: number, colonne?: number, pile?: string) => {
      const cle = `${message}|${source}|${ligne}`;
      if (envoyees >= MAX_PAR_PAGE || deja.has(cle)) return;
      deja.add(cle);
      envoyees++;
      void fetch("/api/jarvis/logs/navigateur", {
        method: "POST",
        body: JSON.stringify({
          message: message.slice(0, 500),
          page: window.location.pathname.slice(0, 200),
          source: source?.slice(0, 300),
          ligne,
          colonne,
          pile: pile?.slice(0, 4000),
        }),
        keepalive: true,
      }).catch(() => {});
    };
    const surErreur = (e: ErrorEvent) => envoyer(e.message || "Erreur", e.filename, e.lineno, e.colno, e.error instanceof Error ? e.error.stack : undefined);
    const surRejet = (e: PromiseRejectionEvent) => {
      const r = e.reason;
      envoyer(`Promesse rejetée : ${r instanceof Error ? r.message : String(r)}`, undefined, undefined, undefined, r instanceof Error ? r.stack : undefined);
    };
    window.addEventListener("error", surErreur);
    window.addEventListener("unhandledrejection", surRejet);
    return () => {
      window.removeEventListener("error", surErreur);
      window.removeEventListener("unhandledrejection", surRejet);
    };
  }, []);
  return null;
}

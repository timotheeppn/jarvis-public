"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

type FileEnAttente = { lire: () => unknown[]; envoyer: () => Promise<number> };

declare global {
  interface Window {
    jarvisNotesEnAttente?: FileEnAttente;
    jarvisSeancesEnAttente?: FileEnAttente;
  }
}

/**
 * Mode « PC éteint » côté app :
 * - enregistre le service worker (public/sw.js), qui montre la page « Jarvis est éteint » au
 *   lieu d'un écran vide quand le serveur ne répond pas ;
 * - envoie les notes écrites et les séances de concentration chronométrées sur cette page
 *   (public/notes-en-attente.js, public/seances-en-attente.js) dès que l'app s'ouvre ou revient
 *   au premier plan, et le dit dans un bandeau.
 * Pas de service worker sur le Jarvis de dev (`next dev`) ni dans les tests (navigateur piloté).
 */
export default function HorsLigne() {
  const [envoyees, setEnvoyees] = useState(0);
  const [seances, setSeances] = useState(0);

  useEffect(() => {
    if (
      "serviceWorker" in navigator &&
      process.env.NODE_ENV === "production" &&
      !navigator.webdriver &&
      window.location.pathname !== "/ecran" // la bande du ScreenPad a son propre écran d'attente
    ) {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }
    const envoyer = () => {
      const notes = window.jarvisNotesEnAttente;
      if (notes && notes.lire().length > 0) {
        void notes.envoyer().then((n) => n > 0 && setEnvoyees((x) => x + n));
      }
      const file = window.jarvisSeancesEnAttente;
      if (file && file.lire().length > 0) {
        void file.envoyer().then((n) => n > 0 && setSeances((x) => x + n));
      }
    };
    envoyer();
    window.addEventListener("load", envoyer, { once: true }); // script pas encore lu
    const visible = () => document.visibilityState === "visible" && envoyer();
    document.addEventListener("visibilitychange", visible);
    window.addEventListener("online", envoyer);
    return () => {
      document.removeEventListener("visibilitychange", visible);
      window.removeEventListener("online", envoyer);
      window.removeEventListener("load", envoyer);
    };
  }, []);

  if (envoyees === 0 && seances === 0) return null;
  const fermer = () => {
    setEnvoyees(0);
    setSeances(0);
  };
  const morceaux = [
    envoyees > 1 ? `${envoyees} notes écrites hors ligne envoyées à la note du jour` : envoyees === 1 ? "Note écrite hors ligne envoyée à la note du jour" : "",
    seances > 1 ? `${seances} séances de concentration enregistrées` : seances === 1 ? "Séance de concentration enregistrée" : "",
  ].filter(Boolean);
  return (
    <div
      role="status"
      className="fixed inset-x-3 top-[max(12px,env(safe-area-inset-top))] z-50 mx-auto flex max-w-md items-center justify-between gap-3 rounded-[var(--rayon)] border border-[var(--bord-verre)] bg-[var(--verre-fort)] px-4 py-2 text-sm"
    >
      <span>
        {morceaux.join(" · ")}.{" "}
        <Link href={envoyees > 0 ? "/note" : "/concentration"} className="underline" onClick={fermer}>
          Voir
        </Link>
      </span>
      <button type="button" className="min-h-11 px-2" onClick={fermer} aria-label="Fermer">
        ✕
      </button>
    </div>
  );
}

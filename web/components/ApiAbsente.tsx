"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

const PAUSE_MS = 2000;
const ESSAIS_AVANT_AIDE = 15; // environ 30 s : au-delà, ce n'est plus un simple démarrage

/**
 * L'API ne répond pas. Souvent, elle est juste en train de démarrer (migrations de la base) :
 * on réessaie tout seul toutes les 2 s. Après une trentaine de secondes, on affiche l'erreur
 * et la commande pour relancer Jarvis.
 */
export default function ApiAbsente({ detail }: { detail: string }) {
  const router = useRouter();
  const [essais, setEssais] = useState(0);
  useEffect(() => {
    const t = setTimeout(() => {
      setEssais((n) => n + 1);
      router.refresh();
    }, PAUSE_MS);
    return () => clearTimeout(t);
  }, [essais, router]);

  if (essais < ESSAIS_AVANT_AIDE) {
    return (
      <section className="verre p-6" role="status">
        <h2 className="text-xl font-extrabold">Jarvis démarre…</h2>
        <p className="texte-doux mt-2">L&apos;API n&apos;est pas encore prête. Nouvel essai toutes les 2 secondes.</p>
      </section>
    );
  }
  return (
    <section className="verre p-6" role="alert">
      <h2 className="text-xl font-extrabold">Jarvis ne trouve pas son API</h2>
      <p className="texte-doux mt-2">{detail}</p>
      <p className="mt-3">Relance Jarvis dans un terminal, depuis le dossier jarvis (Jarvis continue de réessayer) :</p>
      <pre className="mt-2 overflow-x-auto rounded-xl bg-[var(--verre)] p-3 text-sm">scripts/jarvis-launch.sh stop && scripts/jarvis-launch.sh</pre>
      <p className="texte-doux mt-3 text-sm">
        Le détail est dans le journal : <code>~/.local/state/jarvis/jarvis.log</code> et <code>api.log</code>.
      </p>
    </section>
  );
}

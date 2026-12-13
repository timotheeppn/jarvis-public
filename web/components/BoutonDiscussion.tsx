"use client";

import { MessageCircle, X } from "lucide-react";
import { useEffect, useState } from "react";

import ChatJarvis from "@/components/ChatJarvis";
import type { MessageJarvis } from "@/lib/types";

/**
 * « Parler à Jarvis » du tableau de bord : un bouton qui ouvre la discussion dans un panneau
 * posé en bas à droite (au-dessus du contenu, sans le pousser). Échap ou la croix le ferment.
 */
export default function BoutonDiscussion({ suggestions }: { suggestions: MessageJarvis[] }) {
  const [ouvert, setOuvert] = useState(false);
  useEffect(() => {
    if (ouvert) document.getElementById("question-jarvis")?.focus({ preventScroll: true });
  }, [ouvert]);
  return (
    <>
      <button
        type="button"
        className="bouton pilule flex min-h-11 w-full items-center justify-center gap-2 font-semibold"
        aria-expanded={ouvert}
        aria-controls="discussion-jarvis"
        onClick={() => setOuvert(!ouvert)}
      >
        <MessageCircle aria-hidden className="h-4 w-4" />
        Parler à Jarvis
      </button>
      {ouvert && (
        <div
          id="discussion-jarvis"
          className="apparition fixed right-[calc(1rem+var(--zone-droite))] bottom-[calc(1rem+var(--zone-bas))] z-40 flex max-h-[70dvh] w-[min(30rem,calc(100vw-2rem))] flex-col gap-2 rounded-2xl border border-[var(--bord-verre)] bg-[var(--fond-2)] p-4"
          onKeyDown={(e) => e.key === "Escape" && setOuvert(false)}
        >
          <div className="flex items-center justify-between">
            <span className="text-sm font-bold">Jarvis</span>
            <button type="button" className="grid h-11 w-11 place-items-center rounded-xl hover:bg-[var(--bord-verre)]" aria-label="Fermer la discussion" onClick={() => setOuvert(false)}>
              <X aria-hidden className="h-4 w-4" />
            </button>
          </div>
          <ChatJarvis suggestions={suggestions} />
        </div>
      )}
    </>
  );
}

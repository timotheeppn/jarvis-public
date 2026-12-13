"use client";

import { useEffect, useState } from "react";

import ChatJarvis from "@/components/ChatJarvis";
import Reacteur from "@/components/Reacteur";
import type { MessageJarvis } from "@/lib/types";

/**
 * Centre de l'accueil : le cercle de Jarvis seul. Un clic (ou Entrée) dessus fait apparaître la
 * discussion en bas et y place le curseur ; un second clic la referme, Échap aussi.
 */
export default function CoeurJarvis({ suggestions }: { suggestions: MessageJarvis[] }) {
  const [ouvert, setOuvert] = useState(false);

  useEffect(() => {
    if (!ouvert) return;
    const champ = document.getElementById("question-jarvis");
    champ?.focus({ preventScroll: true });
    // Au téléphone, la discussion est sous le cercle : on la fait venir. Sur grand écran, Jarvis est
    // figé (accueil en deux vues) et la discussion y tient : défiler le ferait reculer.
    if (!matchMedia("(min-width: 80rem) and (min-height: 43rem)").matches) champ?.scrollIntoView({ block: "nearest" });
  }, [ouvert]);

  return (
    <div className="hud-coeur grid grid-cols-1 min-w-0 gap-4">
      <div className="grid grid-cols-1 min-h-0 place-items-center">
        <div className="aspect-square w-[min(72vw,18rem)] sm:w-[min(50vw,24rem)] hud:h-full hud:w-auto hud:max-w-full">
          <button
            type="button"
            aria-label="Parler à Jarvis"
            aria-expanded={ouvert}
            aria-controls="discussion-jarvis"
            className="block aspect-square h-full w-full cursor-pointer rounded-full"
            onClick={() => setOuvert(!ouvert)}
          >
            <Reacteur />
          </button>
        </div>
      </div>
      {ouvert && (
        <div id="discussion-jarvis" className="apparition flex min-h-0 min-w-0 flex-col" onKeyDown={(e) => e.key === "Escape" && setOuvert(false)}>
          <ChatJarvis suggestions={suggestions} />
        </div>
      )}
    </div>
  );
}

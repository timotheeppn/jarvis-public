"use client";

import { LienAnime } from "@/components/Liens";
import { usePagesVisibles } from "@/components/PagesVisibles";
import { ouvrirPalette } from "@/lib/palette";

/** Sous les accueils en cartes (PC et iPad) : les pages du quotidien sans carte, puis tout le menu. */
export default function LiensAccueil({ pages: slugs = [] }: { pages?: string[] }) {
  const pages = usePagesVisibles().filter((p) => slugs.includes(p.slug));
  return (
    <nav aria-label="Autres accès" className="ecran-raccourcis flex flex-none flex-wrap justify-center max-md:hidden">
      {pages.map((p) => (
        <LienAnime key={p.slug} href={`/${p.slug}`} direction={p.cote}>
          {p.titre}
        </LienAnime>
      ))}
      <button type="button" onClick={ouvrirPalette}>
        Toutes les pages
      </button>
    </nav>
  );
}

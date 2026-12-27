"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import { useTransitions, type Direction } from "@/components/Transitions";
import { PAGES } from "@/lib/pages";

const clicSimple = (e: React.MouseEvent) => !(e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0);

// Lien qui anime la navigation dans un sens donné (et reste un vrai lien : clic molette, Ctrl+clic…).
export function LienAnime({ href, direction, className, children, ...reste }: { href: string; direction?: Direction; className?: string; children: ReactNode; "aria-label"?: string; "data-h"?: number; "data-grande"?: boolean }) {
  const { naviguer } = useTransitions();
  return (
    <Link
      href={href}
      className={className}
      {...reste}
      onClick={(e) => {
        if (!clicSimple(e)) return;
        e.preventDefault();
        naviguer(href, direction);
      }}
    >
      {children}
    </Link>
  );
}

// Bouton « Menu » : retour à l'accueil depuis une page (sur les grandes cartes pour celles du bas,
// sinon sur Jarvis), jamais à la page précédente : animation dans le sens inverse de l'aller. La flèche montre où est l'accueil : une
// page ouverte depuis la colonne de gauche de Jarvis y retourne vers la droite (bouton à droite,
// « Menu → ») ; depuis les cartes du tableau de bord (en bas), vers le haut ; sinon vers la gauche.
export function RetourAujourdhui() {
  const { accueil } = useTransitions();
  const chemin = usePathname();
  const cote = PAGES.find((p) => `/${p.slug}` === chemin)?.cote;
  const texte = cote === "gauche" ? "Menu →" : cote === "bas" ? "↑ Menu" : "← Menu";
  return (
    <div className={cote === "gauche" ? "flex justify-end" : "flex"}>
      <Link
        href="/"
        aria-label="Retour au menu"
        className="bouton pilule compact !px-3 text-sm"
        onClick={(e) => {
          if (!clicSimple(e)) return;
          e.preventDefault();
          accueil();
        }}
      >
        {texte}
      </Link>
    </div>
  );
}

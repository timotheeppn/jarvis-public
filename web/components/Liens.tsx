"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import { useTransitions, type Direction } from "@/components/Transitions";
import { PAGES } from "@/lib/pages";

const clicSimple = (e: React.MouseEvent) => !(e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0);

// Lien qui anime la navigation dans un sens donné (et reste un vrai lien : clic molette, Ctrl+clic…).
export function LienAnime({ href, direction, className, children, ...reste }: { href: string; direction?: Direction; className?: string; children: ReactNode; "aria-label"?: string }) {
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

// Retour à Aujourd'hui (l'accueil) depuis une page, jamais à la page précédente : animation dans
// le sens inverse de l'aller. La flèche montre où est l'accueil : une page ouverte depuis la
// colonne de gauche de Jarvis y retourne vers la droite (bouton à droite, « Aujourd'hui → ») ;
// depuis les cartes du tableau de bord (en bas), vers le haut ; sinon vers la gauche.
export function RetourAujourdhui() {
  const { accueil } = useTransitions();
  const chemin = usePathname();
  const cote = PAGES.find((p) => `/${p.slug}` === chemin)?.cote;
  const texte = cote === "gauche" ? "Aujourd'hui →" : cote === "bas" ? "↑ Aujourd'hui" : "← Aujourd'hui";
  return (
    <div className={cote === "gauche" ? "flex justify-end" : undefined}>
      <Link
        href="/"
        aria-label="Retour à Aujourd'hui"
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

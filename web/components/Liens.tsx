"use client";

import { ArrowUp } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import DernieresNotifications from "@/components/DernieresNotifications";
import { useTransitions } from "@/components/Transitions";

const clicSimple = (e: React.MouseEvent) => !(e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0);

// Lien dont la page s'ouvre depuis la carte touchée (et reste un vrai lien : clic molette, Ctrl+clic…).
export function LienAnime({ href, className, children, ...reste }: { href: string; className?: string; children: ReactNode; "aria-label"?: string; "data-h"?: number; "data-grande"?: boolean }) {
  const { naviguer } = useTransitions();
  return (
    <Link
      href={href}
      className={className}
      {...reste}
      onClick={(e) => {
        if (!clicSimple(e)) return;
        e.preventDefault();
        naviguer(href, e.currentTarget);
      }}
    >
      {children}
    </Link>
  );
}

// Bande « Menu » : retour à l'accueil, à la vue d'où la page a été ouverte, jamais à la page
// précédente. La même partout, sur toute la largeur du contenu : elle ne change pas de place d'une page ou
// d'un appareil à l'autre. Les dernières notifications y défilent ; toucher n'importe où ramène au menu.
export function RetourAujourdhui() {
  const { accueil } = useTransitions();
  return (
    <div className="bande-menu">
      <Link
        href="/"
        aria-label="Retour au menu"
        className="bouton pilule compact"
        onClick={(e) => {
          if (!clicSimple(e)) return;
          e.preventDefault();
          accueil();
        }}
      >
        <ArrowUp aria-hidden size={16} /> Menu
      </Link>
      <DernieresNotifications />
    </div>
  );
}

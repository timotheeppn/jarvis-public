"use client";

import { LayoutGrid } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

import { CLE_VUE, EVENEMENT_JARVIS } from "@/components/DeuxVues";
import { usePagesVisibles } from "@/components/PagesVisibles";
import { CLE_ORIGINE } from "@/components/Transitions";
import { hrefPage } from "@/lib/pages";

/**
 * Barre d'onglets du téléphone (sous 768 px, ou tactile en portrait), en bas de l'écran, à portée de
 * pouce : les pages marquées `onglet` dans `lib/pages.ts` (Jarvis, Concentration), puis « Menu », toutes
 * les pages en cartes (/menu). Elle remplace le bouton menu flottant, caché à cette taille. Au-dessus de
 * la barre d'accueil de l'iPhone grâce à --zone-bas.
 *
 * Réactivité : l'onglet touché s'allume tout de suite (sans attendre la page) et la navigation
 * se fait sans animation. Pas d'écran de chargement (loading.tsx) : il cassait les changements de
 * jour dans une même page et laissait les formulaires inactifs un instant après l'affichage.
 */
export default function BarreOnglets() {
  const chemin = usePathname();
  const [vise, setVise] = useState<string | null>(null);
  useEffect(() => {
    setVise(null);
    if (chemin !== "/" && chemin !== "/menu") return;
    try {
      sessionStorage.setItem(CLE_ORIGINE, chemin);
    } catch {
      /* stockage indisponible : le bouton « Menu » des pages ramène à l'accueil */
    }
  }, [chemin]);
  const courant = vise ?? chemin;
  const onglets = [...usePagesVisibles().filter((p) => p.onglet).map((p) => ({ href: hrefPage(p), nom: p.onglet!, Icone: p.icone })), { href: "/menu", nom: "Menu", Icone: LayoutGrid }];
  // « Jarvis » montre toujours la nébuleuse, même si l'accueil était sur les cartes.
  const toucher = (href: string) => {
    setVise(href);
    if (href !== "/") return;
    try {
      sessionStorage.setItem(CLE_VUE, "1");
    } catch {
      /* stockage indisponible : l'accueil s'ouvre déjà sur Jarvis */
    }
    window.dispatchEvent(new Event(EVENEMENT_JARVIS));
  };
  return (
    <nav aria-label="Navigation principale" className="barre-onglets verre-dock md:hidden">
      <ul className="flex">
        {onglets.map(({ href, nom, Icone }) => {
          const actif = courant === href;
          return (
            <li key={href} className="flex-1">
              <Link href={href} aria-current={actif ? "page" : undefined} className="onglet-bas" onClick={() => toucher(href)}>
                <Icone aria-hidden size={22} strokeWidth={actif ? 2.4 : 1.8} />
                <span>{nom}</span>
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

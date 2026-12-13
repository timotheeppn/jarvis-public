"use client";

import { Menu } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

import { ouvrirPalette } from "@/lib/palette";
import { usePagesVisibles } from "@/components/PagesVisibles";
import { hrefPage } from "@/lib/pages";

/**
 * Barre d'onglets du téléphone (sous 768 px), en bas de l'écran, à portée de pouce : les pages
 * marquées `onglet` dans `lib/pages.ts`, puis « Plus » qui ouvre le menu complet (la palette).
 * Elle remplace le bouton menu flottant, caché à cette taille. Au-dessus de la barre d'accueil
 * de l'iPhone grâce à --zone-bas.
 *
 * Réactivité : l'onglet touché s'allume tout de suite (sans attendre la page) et la navigation
 * se fait sans animation. Pas d'écran de chargement (loading.tsx) : il cassait les changements de
 * jour dans une même page et laissait les formulaires inactifs un instant après l'affichage.
 */
export default function BarreOnglets() {
  const chemin = usePathname();
  const [vise, setVise] = useState<string | null>(null);
  useEffect(() => setVise(null), [chemin]);
  const courant = vise ?? chemin;
  const onglets = usePagesVisibles().filter((p) => p.onglet);
  return (
    <nav aria-label="Navigation principale" className="barre-onglets verre-dock md:hidden">
      <ul className="grid grid-cols-5">
        {onglets.map((p) => {
          const Icone = p.icone;
          const href = hrefPage(p);
          const actif = courant === href;
          return (
            <li key={href}>
              <Link href={href} aria-current={actif ? "page" : undefined} className="onglet-bas" onClick={() => setVise(href)}>
                <Icone aria-hidden size={22} strokeWidth={actif ? 2.4 : 1.8} />
                <span>{p.onglet}</span>
              </Link>
            </li>
          );
        })}
        <li>
          <button type="button" className="onglet-bas" aria-haspopup="dialog" aria-label="Plus : ouvrir le menu" onClick={ouvrirPalette}>
            <Menu aria-hidden size={22} strokeWidth={1.8} />
            <span>Plus</span>
          </button>
        </li>
      </ul>
    </nav>
  );
}

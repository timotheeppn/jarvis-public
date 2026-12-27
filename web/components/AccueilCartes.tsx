import { Suspense, type ReactNode } from "react";

import CarteOnglet, { contenuOnglet, type Taille } from "@/components/CarteOnglet";
import type { Aujourdhui, Bilan, CartesAccueil, Objectif, TableauPilote } from "@/lib/types";

/** Données déjà lues, et lectures lentes que la page n'attend pas (partagées avec les cartes du bas). */
export type Lectures = { jour: Aujourdhui; objectifs: Objectif[]; accueil: CartesAccueil; bilan: () => Promise<Bilan | null>; pilote: () => Promise<TableauPilote | null>; masquees: string[] };
type Options = { taille: Taille; part?: number; nu?: boolean };

async function CarteLue({ slug, l, nu, ...reste }: Options & { slug: string; l: Lectures }) {
  const [bilan, pilote] = await Promise.all([["sport", "finances", "bilan"].includes(slug) ? l.bilan() : null, slug === "pilote" ? l.pilote() : null]);
  const { corps, ...contenu } = contenuOnglet(slug, { ...l, bilan, pilote });
  return <CarteOnglet slug={slug} {...contenu} corps={nu ? undefined : corps} {...reste} />;
}

/** Carte d'un onglet, remplie dès que ses données arrivent ; rien si la page est cachée. `nu` : sans graphe. */
export function carte(slug: string, l: Lectures, options: Options): ReactNode {
  if (l.masquees.includes(slug)) return null;
  const { taille, part } = options;
  return (
    <Suspense fallback={<CarteOnglet slug={slug} taille={taille} part={part} />}>
      <CarteLue slug={slug} l={l} {...options} />
    </Suspense>
  );
}

// Groupes de cartes : la place se partage selon `part` (233, 144 : deux termes voisins de Fibonacci,
// donc au nombre d'or). Une page cachée laisse sa place à sa voisine.
const Rang = ({ part, children }: { part: number; children: ReactNode }) => (
  <div className="flex min-h-0 basis-0 gap-[13px]" style={{ flexGrow: part }}>
    {children}
  </div>
);
/**
 * Les 6 domaines de l'accueil d'origine, en cartes et du même côté (chaque page s'ouvre et se referme
 * par ce côté), mais sans symétrie : une grande colonne à gauche, une étroite à droite
 * (accueil « Nébuleuse et cartes », PC et iPad).
 */
export function CartesGauche({ l }: { l: Lectures }) {
  return (
    <>
      <Rang part={233}>{carte("ecole", l, { taille: 1 })}</Rang>
      <Rang part={144}>
        {carte("sport", l, { taille: 3, part: 233 })}
        {carte("concentration", l, { taille: 4, part: 144 })}
      </Rang>
    </>
  );
}
export function CartesDroite({ l }: { l: Lectures }) {
  return (
    <>
      <Rang part={144}>{carte("journal", l, { taille: 4 })}</Rang>
      <Rang part={233}>{carte("objectifs", l, { taille: 3 })}</Rang>
      <Rang part={144}>{carte("projet-perso", l, { taille: 4 })}</Rang>
    </>
  );
}

/** Les mêmes sur téléphone, sous la nébuleuse : elles tiennent sur un écran d'iPhone. */
export function CartesTelephone({ l }: { l: Lectures }) {
  return (
    <nav aria-label="Onglets principaux" className="cartes-telephone">
      <Rang part={178}>{carte("ecole", l, { taille: 1 })}</Rang>
      <Rang part={178}>{carte("objectifs", l, { taille: 2 })}</Rang>
      <Rang part={110}>
        {carte("sport", l, { taille: 4, part: 233 })}
        {carte("concentration", l, { taille: 4, part: 144, nu: true })}
      </Rang>
      <Rang part={110}>
        {carte("journal", l, { taille: 4, part: 144 })}
        {carte("projet-perso", l, { taille: 4, part: 233 })}
      </Rang>
    </nav>
  );
}

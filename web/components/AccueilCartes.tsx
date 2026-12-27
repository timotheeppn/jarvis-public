import { Suspense, type ReactNode } from "react";

import { CarteAgenda } from "@/components/AgendaDuJour";
import CarteOnglet, { contenuOnglet, type Taille } from "@/components/CarteOnglet";
import type { Bilan, CartesAccueil, TableauPilote } from "@/lib/types";

/** Lectures lentes, partagées avec les grandes cartes du bas : la page ne les attend pas. */
export type Lectures = { accueil: CartesAccueil; bilan: () => Promise<Bilan | null>; pilote: () => Promise<TableauPilote | null>; masquees: string[] };
type Options = { taille: Taille; part?: number; nu?: boolean };

async function CarteLue({ slug, l, nu, ...reste }: Options & { slug: string; l: Lectures }) {
  const [bilan, pilote] = await Promise.all([slug === "pilote" ? null : l.bilan(), slug === "pilote" ? l.pilote() : null]);
  const { corps, ...contenu } = contenuOnglet(slug, { accueil: l.accueil, bilan, pilote });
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
const Pile = ({ part, children }: { part: number; children: ReactNode }) => (
  <div className="flex min-h-0 min-w-0 basis-0 flex-col gap-[13px]" style={{ flexGrow: part }}>
    {children}
  </div>
);

/** Les 7 cartes de part et d'autre de la nébuleuse (accueil « Nébuleuse et cartes », PC et iPad). */
export function CartesGauche({ l }: { l: Lectures }) {
  return (
    <>
      {!l.masquees.includes("agenda") && <CarteAgenda taille={2} part={233} ruban lignes={2} />}
      <Rang part={144}>
        {carte("sport", l, { taille: 3, part: 233 })}
        {carte("bilan", l, { taille: 4, part: 144 })}
      </Rang>
    </>
  );
}
export function CartesDroite({ l }: { l: Lectures }) {
  return (
    <>
      <Rang part={144}>{carte("ecole", l, { taille: 2 })}</Rang>
      <Rang part={233}>
        {carte("pilote", l, { taille: 2, part: 233 })}
        <Pile part={144}>
          {carte("finances", l, { taille: 4, part: 233 })}
          {carte("concentration", l, { taille: 4, part: 144, nu: true })}
        </Pile>
      </Rang>
    </>
  );
}

/** Les mêmes sur téléphone, sous la nébuleuse : elles tiennent sur un écran d'iPhone. */
export function CartesTelephone({ l }: { l: Lectures }) {
  return (
    <nav aria-label="Onglets principaux" className="cartes-telephone">
      {!l.masquees.includes("agenda") && <CarteAgenda taille={1} part={178} lignes={2} />}
      <Rang part={144}>{carte("ecole", l, { taille: 2 })}</Rang>
      <Rang part={178}>
        {carte("pilote", l, { taille: 2, part: 233 })}
        <Pile part={144}>
          {carte("finances", l, { taille: 4, part: 110, nu: true })}
          {carte("concentration", l, { taille: 4, part: 89, nu: true })}
        </Pile>
      </Rang>
      <Rang part={89}>
        {carte("sport", l, { taille: 4, part: 233, nu: true })}
        {carte("bilan", l, { taille: 4, part: 144, nu: true })}
      </Rang>
    </nav>
  );
}

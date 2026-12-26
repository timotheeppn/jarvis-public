import ApercuPage, { type Apercus } from "@/components/ApercuPage";
import { LienAnime } from "@/components/Liens";
import { pagesMasquees } from "@/lib/api";
import { PAGES } from "@/lib/pages";

// Pages sans carte sur l'accueil
const AUTRES = ["cours", "finances", "memoire", "bilan", "revue", "pilote", "systeme", "personnalisation"];

/**
 * Vue 2 de l'accueil Jarvis (DeuxVues), en plein écran : les pages sans carte sur l'accueil, en
 * grandes cartes sur deux rangées de 12 colonnes (8 pages : 4 + 4 ; 7 pages cachées comprises :
 * 4, puis 3 plus larges). Chaque carte montre un aperçu de sa page (ApercuPage) et l'ouvre en
 * glissant depuis le bas.
 */
// Largeur d'une carte selon le nombre de cartes de sa rangée (classes écrites en entier pour Tailwind).
const LARGEUR: Record<number, string> = { 1: "lg:col-span-12", 2: "lg:col-span-6", 3: "lg:col-span-4", 4: "lg:col-span-3" };

export default async function CartesPages({ apercus }: { apercus: Apercus }) {
  const masquees = await pagesMasquees();
  const maintenant = new Date();
  const pages = AUTRES.filter((slug) => !masquees.includes(slug)).map((slug) => PAGES.find((p) => p.slug === slug)!);
  const haut = Math.ceil(pages.length / 2); // cartes de la 1re rangée ; la 2e prend le reste
  return (
    <nav aria-label="Autres pages" className="grid min-h-full grid-cols-12 grid-rows-2 gap-5 2xl:gap-6">
      {pages.map((p, i) => {
        const apercu = ApercuPage({ slug: p.slug, a: apercus, maintenant });
        return (
          <LienAnime
            key={p.slug}
            href={`/${p.slug}`}
            direction="bas"
            className={`verre bloc flex min-h-40 min-w-0 flex-col gap-3 p-6 transition-colors hover:border-[var(--bord-survol)] 2xl:p-8 col-span-6 ${LARGEUR[i < haut ? haut : pages.length - haut] ?? "lg:col-span-3"}`}
          >
            <span className="text-[clamp(1.4rem,2vw,2.6rem)] leading-tight font-extrabold tracking-tight">{p.titre}</span>
            <span className="texte-doux line-clamp-2 text-sm 2xl:text-base">{p.resume}</span>
            {/* Aperçu (chiffre clé, courbe, barre ou courte liste) poussé en bas de la carte */}
            {apercu && <span className="mt-auto flex min-w-0 flex-col gap-2">{apercu}</span>}
          </LienAnime>
        );
      })}
    </nav>
  );
}

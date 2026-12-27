import { LienAnime } from "@/components/Liens";
import { pagesMasquees } from "@/lib/api";
import { hrefPage, PAGES } from "@/lib/pages";

export const dynamic = "force-dynamic";

// Rangées du menu, de la plus utile à la moins utile. `h` : hauteur (termes de Fibonacci) ; dans une
// rangée, la première carte est 1,618 fois plus large que la seconde, ou l'inverse (`inverse`).
const RANGEES: { h: 144 | 89 | 55; pages: string[]; inverse?: boolean }[] = [
  { h: 144, pages: ["note", "journal"] },
  { h: 144, pages: ["agenda", "ecole"], inverse: true },
  { h: 89, pages: ["pilote", "sport"] },
  { h: 89, pages: ["bilan", "finances"], inverse: true },
  { h: 89, pages: ["objectifs", "projet-perso"] },
  { h: 89, pages: ["revue", "cours"], inverse: true },
  { h: 55, pages: ["automatisations", "memoire"] },
  { h: 55, pages: ["systeme", "personnalisation"], inverse: true },
];

/** Menu du téléphone : toutes les pages sans onglet en bas, en cartes de tailles adaptées à leur usage. */
export default async function PageMenu() {
  const masquees = await pagesMasquees();
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-4">
      <h1 className="text-3xl font-extrabold tracking-tight">Menu</h1>
      <nav aria-label="Toutes les pages" className="flex flex-col gap-2">
        {RANGEES.map(({ h, pages, inverse }) => (
          <div key={pages[0]} className="flex gap-2">
            {pages
              .filter((slug) => !masquees.includes(slug))
              .map((slug) => {
                const p = PAGES.find((x) => x.slug === slug)!;
                const Icone = p.icone;
                const grande = (pages.indexOf(slug) === 0) !== Boolean(inverse);
                return (
                  <LienAnime key={slug} href={hrefPage(p)} direction="bas" className="carte-menu verre" data-h={h} data-grande={grande || undefined}>
                    <Icone aria-hidden size={h === 144 ? 28 : 20} strokeWidth={1.8} className="flex-none text-[var(--accent)]" />
                    <span className="min-w-0">
                      <span className="block font-bold">{p.titre}</span>
                      {h === 144 && <span className="texte-doux line-clamp-2 text-[13px] leading-snug">{p.resume}</span>}
                    </span>
                  </LienAnime>
                );
              })}
          </div>
        ))}
      </nav>
    </div>
  );
}

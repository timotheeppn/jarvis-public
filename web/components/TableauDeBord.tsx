"use client";

import Link from "next/link";

import BoutonDiscussion from "@/components/BoutonDiscussion";
import ChronoVue from "@/components/ChronoVue";
import { AFaire, type Donnees, Maintenant, Ruban, Statut, Suivi, TitreSection, useJournee } from "@/components/Journee";
import { LienAnime } from "@/components/Liens";
import Meteo from "@/components/Meteo";
import TitreJour from "@/components/TitreJour";
import { decouper, duree, heure, type Instant } from "@/lib/ecran";
import { PAGES } from "@/lib/pages";
import type { Aujourdhui } from "@/lib/types";

const pluriel = (n: number, mot: string) => `${n} ${mot}${n > 1 ? "s" : ""}`;

/** Un domaine : nom et chiffre clé, sans cadre ; toute la case mène à la page. */
function Domaine({ slug, valeur, detail }: { slug: string; valeur: string; detail?: string }) {
  const page = PAGES.find((p) => p.slug === slug)!;
  return (
    <LienAnime
      href={`/${slug}`}
      direction={page.cote}
      className="flex min-h-14 min-w-0 flex-col justify-center rounded-xl px-3 py-1 transition-colors hover:bg-[var(--bord-verre)]"
    >
      <span className="texte-doux truncate text-sm">{page.titre}</span>
      <span className="sr-only"> : </span>
      <span className="truncate font-semibold tabular-nums">{valeur}</span>
      {detail && (
        <span className="texte-doux hidden truncate text-xs 2xl:block">
          <span className="sr-only"> · </span>
          {detail}
        </span>
      )}
    </LienAnime>
  );
}

/**
 * Accueil « Tableau de bord » (au choix dans Personnalisation : il remplace la nébuleuse), dans
 * l'esprit de la bande du ScreenPad dont il reprend les morceaux (Journee.tsx) : ce qui est prévu
 * maintenant et l'outil de concentration, la journée en ruban sur toute la largeur, puis les tâches
 * à cocher, les échéances (ou la semaine) et « Mes domaines », chacun sous son titre. Sur grand écran en paysage, il
 * tient sur un écran (les listes défilent seules) : c'est la vue 1 de DeuxVues. Sur téléphone, tout
 * s'empile, et la suite de la journée est aussi écrite en toutes lettres sous le ruban.
 */
export default function TableauDeBord({
  donnees,
  instant,
  aujourdhui,
  masquees,
}: {
  donnees: Donnees;
  instant: Instant;
  aujourdhui: Aujourdhui;
  masquees: string[];
}) {
  const journee = useJournee({ donnees, instant });
  const { jour, minute, moments, occupe, planifier } = journee;
  const d = journee.d ?? donnees;
  const objectifs = (d.objectifs?.objectifs ?? []).filter((o) => o.statut === "actif");
  const enRetard = objectifs.filter((o) => o.etat !== "ok").length;
  const journeeEntiere = (d.agenda?.evenements ?? []).filter((e) => e.journee && e.debut.slice(0, 10) === jour);
  const aSuivre = moments.filter((m) => m.debut > minute);
  const p = aujourdhui.progression;
  const cartes = d.accueil;
  const aRendre = cartes?.devoirs.filter((d) => d.important) ?? [];
  const domaines = cartes
    ? [
        { slug: "concentration", valeur: duree(cartes.concentration.aujourdhui_min), detail: `Moyenne ${duree(cartes.concentration.moyenne_7j_min)} par jour` },
        { slug: "sport", valeur: cartes.sport.seances_7j ? `${pluriel(cartes.sport.seances_7j, "séance")} / 7 j` : "Repos" },
        { slug: "ecole", valeur: aRendre.length ? `${aRendre.length} à rendre` : "Rien à rendre", detail: aRendre[0]?.titre },
        { slug: "objectifs", valeur: objectifs.length ? pluriel(objectifs.length, "actif") : "Aucun", detail: enRetard ? `${enRetard} en retard` : undefined },
        { slug: "projet-perso", valeur: `NLH ${cartes.nlh_todo.faites}/${cartes.nlh_todo.total}`, detail: cartes.nlh_todo.prochaines[0]?.libelle },
        { slug: "journal", valeur: `${p.fait}/${p.total} champs`, detail: p.total > p.fait ? `${p.total - p.fait} à remplir` : "Journée complète" },
      ].filter((x) => !masquees.includes(x.slug))
    : [];

  return (
    <div className="flex flex-col gap-6 hud:h-[calc(100dvh-2rem-var(--zone-haut)-var(--zone-bas))] hud:gap-5">
      <header className="flex flex-none flex-wrap items-center justify-between gap-x-6 gap-y-2">
        <TitreJour titre="Aujourd'hui" date={jour} />
        <Meteo />
        <div className="ecran-raccourcis -mx-3 flex min-w-0 flex-wrap items-center gap-1">
          <Statut journee={journee} />
          {d.semaine?.revue.due && <Link href="/revue">Faire la revue</Link>}
        </div>
      </header>

      {/* Empilé, le ruban (order-2) passe entre « Maintenant » et l'outil de concentration. */}
      <div className="contents flex-none gap-10 lg:grid lg:grid-cols-[minmax(0,1fr)_auto]">
        <div className="tableau-maintenant order-1 flex min-w-0 flex-col gap-4">
          <Maintenant moments={moments} minute={minute} />
          {journeeEntiere.length > 0 && <p className="line-clamp-2 text-[15px]">Toute la journée : {journeeEntiere.map((e) => e.titre).join(", ")}</p>}
          <div className="w-fit max-w-full">
            <BoutonDiscussion suggestions={aujourdhui.messages} />
          </div>
        </div>
        <div className="order-3 min-w-0 lg:border-l lg:border-[var(--bord-survol)] lg:pl-10">
          {d.minuteur && d.objectifs ? (
            <ChronoVue bande raccourcis={false} initial={d.minuteur} domaines={d.objectifs.domaines} objectifs={objectifs} />
          ) : (
            <p className="texte-doux">Le minuteur ne répond pas encore.</p>
          )}
        </div>
      </div>

      <div className="order-2 flex-none lg:order-none">
        <TitreSection titre="Ma journée">
          <button type="button" className="lien-section" disabled={occupe} onClick={planifier}>
            Planifier ma journée
          </button>
        </TitreSection>
        <Ruban moments={moments} minute={minute} />
        {aSuivre.length > 0 && (
          <ol aria-label="Suite de la journée" className="mt-3 flex flex-col gap-2 md:hidden">
            {aSuivre.map((m) => (
              <li key={`${m.debut}-${m.titre}`} className="flex gap-3 text-[15px] leading-snug">
                <span className="texte-doux flex-none font-mono tabular-nums">{heure(m.debut)}</span>
                <span className="min-w-0">{decouper(m.titre).uv ? `${decouper(m.titre).uv} · ${decouper(m.titre).texte}` : m.titre}</span>
              </li>
            ))}
          </ol>
        )}
      </div>

      <div className="tableau-colonnes order-4 grid min-h-0 flex-1 lg:order-none grid-cols-1 gap-8 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)_minmax(0,1fr)] lg:gap-0">
        <AFaire
          journee={journee}
          lien={
            <Link href="/agenda" className="lien-section">
              Tout voir
            </Link>
          }
        />
        <Suivi journee={journee} titre />
        <section aria-label="Mes domaines" className="flex min-h-0 min-w-0 flex-col">
          <TitreSection titre="Mes domaines" />
          <nav aria-label="Domaines" className="ecran-liste -mx-3 grid grid-cols-2 content-start gap-x-2 gap-y-1">
            {domaines.map((x) => (
              <Domaine key={x.slug} {...x} />
            ))}
          </nav>
        </section>
      </div>
    </div>
  );
}

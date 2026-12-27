"use client";

import Link from "next/link";
import type { ReactNode } from "react";

import { resumeAgenda } from "@/components/AgendaDuJour";
import BoutonDiscussion from "@/components/BoutonDiscussion";
import ChronoVue from "@/components/ChronoVue";
import { AFaire, type Donnees, Statut, useJournee } from "@/components/Journee";
import { LienAnime } from "@/components/Liens";
import LiensAccueil from "@/components/LiensAccueil";
import Meteo from "@/components/Meteo";
import Ruban from "@/components/Ruban";
import TitreJour from "@/components/TitreJour";
import type { Instant } from "@/lib/ecran";
import type { Aujourdhui } from "@/lib/types";

/**
 * Accueil « Tableau de bord » (au choix dans Personnalisation) : les 7 onglets principaux en mosaïque,
 * chaque carte environ 1,618 fois plus grande que la suivante (`.tableau-onglets`, globals.css). La
 * carte Agenda porte la journée en ruban et les tâches à cocher, la carte Concentration le minuteur.
 * Sur grand écran en paysage, tout tient sur un écran : c'est la vue 1 de DeuxVues. Sur téléphone,
 * les cartes s'empilent, celles où l'on agit d'abord. `cartes` : celles que le serveur remplit,
 * vides si leur page est cachée (les voisines prennent la place).
 */
export default function TableauDeBord({ donnees, instant, aujourdhui, masquees, cartes }: { donnees: Donnees; instant: Instant; aujourdhui: Aujourdhui; masquees: string[]; cartes: Record<"ecole" | "pilote" | "finances" | "sport" | "bilan", ReactNode> }) {
  const journee = useJournee({ donnees, instant });
  const { jour, minute, moments, occupe, planifier } = journee;
  const d = journee.d ?? donnees;
  const journeeEntiere = (d.agenda?.evenements ?? []).filter((e) => e.journee && e.debut.slice(0, 10) === jour);
  const { valeur, detail } = resumeAgenda(moments, minute);

  return (
    <div className="flex flex-col gap-3 hud:h-[calc(100dvh-2rem-var(--zone-haut)-var(--zone-bas))]">
      <header className="flex flex-none flex-wrap items-center justify-between gap-x-6 gap-y-2">
        <TitreJour titre="Aujourd'hui" date={jour} />
        <div>
          <BoutonDiscussion suggestions={aujourdhui.messages} />
        </div>
        <Meteo />
        <div className="ecran-raccourcis -mx-3 flex min-w-0 flex-wrap items-center gap-1 empty:hidden">
          <Statut journee={journee} />
          {d.semaine?.revue.due && <Link href="/revue">Faire la revue</Link>}
        </div>
      </header>

      <div className="tableau-onglets">
        <div className="groupe colonne" style={{ flexGrow: 1.618 }}>
          <section aria-label="Agenda et tâches" data-onglet="agenda" data-taille={1} className="carte-onglet verre">
            <div className="tete-agenda">
              <LienAnime href="/agenda" direction="droite" className="flex min-w-0 flex-col rounded-lg">
                <span className="nom">Agenda</span>
                <span className="sr-only"> : </span>
                <span className="valeur truncate">{valeur}</span>
                <span className="detail texte-doux">
                  <span className="sr-only"> · </span>
                  {detail}
                  {journeeEntiere.length > 0 && ` · toute la journée : ${journeeEntiere.map((e) => e.titre).join(", ")}`}
                </span>
              </LienAnime>
              <Ruban moments={moments} minute={minute} />
            </div>
            <AFaire
              journee={journee}
              lien={
                <button type="button" className="lien-section" disabled={occupe} onClick={planifier}>
                  Planifier ma journée
                </button>
              }
            />
          </section>
          <div className="groupe rangee">
            {cartes.pilote}
            {!masquees.includes("concentration") && (
              <section aria-label="Concentration" data-onglet="concentration" data-taille={3} className="carte-onglet verre">
                {d.minuteur && d.objectifs ? (
                  <ChronoVue disposition="carte" raccourcis={false} initial={d.minuteur} domaines={d.objectifs.domaines} objectifs={d.objectifs.objectifs.filter((o) => o.statut === "actif")} />
                ) : (
                  <p className="texte-doux">Le minuteur ne répond pas encore.</p>
                )}
              </section>
            )}
          </div>
        </div>
        <div className="groupe colonne" style={{ flexGrow: 1 }}>
          {cartes.ecole}
          {cartes.finances}
          <div className="groupe rangee">
            {cartes.sport}
            {cartes.bilan}
          </div>
        </div>
      </div>
      <LiensAccueil progression={aujourdhui.progression} />
    </div>
  );
}

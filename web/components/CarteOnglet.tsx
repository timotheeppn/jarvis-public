import type { ReactNode } from "react";

import Carrousel from "@/components/Carrousel";
import { LienAnime } from "@/components/Liens";
import MiniCourbe from "@/components/MiniCourbe";
import { duree } from "@/lib/ecran";
import { PAGES } from "@/lib/pages";
import type { Aujourdhui, Bilan, CartesAccueil, Objectif, TableauPilote } from "@/lib/types";

export type DonneesOnglets = { accueil?: CartesAccueil | null; bilan?: Bilan | null; pilote?: TableauPilote | null; jour?: Aujourdhui; objectifs?: Objectif[] };
export type ContenuOnglet = { valeur?: string; detail?: string; corps?: ReactNode };
/** Rang de la carte : 1, la plus grande. Donne la taille du chiffre (globals.css, suite de Fibonacci). */
export type Taille = 1 | 2 | 3 | 4;

/**
 * Carte d'une page sur l'accueil : nom, chiffre clé, précision, puis une liste ou un graphe qui
 * remplit le reste de la carte. Le lien (nom, valeur, détail) est étiré sur toute la carte ; le contenu reste
 * en dehors. Sans donnée (lecture en cours ou en erreur) : le résumé de la page.
 */
export default function CarteOnglet({ slug, taille, valeur, detail, corps, part = 1 }: ContenuOnglet & { slug: string; taille: Taille; part?: number }) {
  const page = PAGES.find((p) => p.slug === slug)!;
  return (
    <section data-onglet={slug} data-taille={taille} className="carte-onglet verre" style={{ flexGrow: part }}>
      <LienAnime href={`/${slug}`} className="lien-etire flex min-w-0 flex-col">
        <span className="nom">{slug === "finances" ? "Finances" : page.titre}</span>
        <span className="sr-only"> : </span>
        {valeur && <span className="valeur truncate">{valeur}</span>}
        <span className="detail texte-doux">
          <span className="sr-only"> · </span>
          {valeur ? detail : page.resume}
        </span>
      </LienAnime>
      {corps && <div className="contenu">{corps}</div>}
    </section>
  );
}

function Barre({ part, libelle }: { part: number; libelle?: string }) {
  return (
    <span {...(libelle ? { role: "img", "aria-label": libelle } : { "aria-hidden": true })} className="block h-1.5 flex-none overflow-hidden rounded-full bg-[var(--bord-survol)]">
      <span className="block h-full rounded-full bg-[var(--accent)]" style={{ width: `${Math.max(0, Math.min(1, part)) * 100}%` }} />
    </span>
  );
}

type Ligne = { cle: string | number; texte: string; fin?: string; alerte?: boolean; part?: number; coche?: boolean };

/** Liste d'une carte : texte, fin de ligne (date, pourcentage), barre d'avancement ou case. */
function Lignes({ nom, lignes }: { nom: string; lignes: Ligne[] }) {
  return (
    <ul aria-label={nom} className="liste-carte">
      {lignes.map((l) => (
        <li key={l.cle} className="flex flex-col gap-1">
          <span className="flex items-baseline gap-2">
            {l.coche !== undefined && (
              <span aria-hidden className={l.coche ? "text-[var(--ok)]" : "texte-doux"}>
                {l.coche ? "✓" : "○"}
              </span>
            )}
            <span className={`line-clamp-2 min-w-0 flex-1 ${l.coche ? "texte-doux" : "font-semibold"}`}>
              {l.texte}
              {l.coche && <span className="sr-only"> : rempli</span>}
            </span>
            {l.fin && (
              <span className="flex-none tabular-nums" style={{ color: l.alerte ? "var(--alerte)" : "var(--texte-doux)" }}>
                {l.fin}
              </span>
            )}
          </span>
          {l.part !== undefined && <Barre part={l.part} />}
        </li>
      ))}
    </ul>
  );
}

const INITIALES = ["D", "L", "M", "M", "J", "V", "S"];

/** Sept barres, une par jour ; `dernier` : date de la dernière (aujourd'hui, en couleur pleine). */
function Semaine({ nom, minutes, dernier }: { nom: string; minutes: number[]; dernier: string }) {
  const max = Math.max(...minutes, 1);
  const jour = new Date(`${dernier}T00:00:00Z`).getUTCDay();
  return (
    <span role="img" aria-label={`${nom} : ${minutes.map(duree).join(", ")}`} className="semaine-carte">
      {minutes.map((min, i) => (
        <span key={i}>
          <span className="place">
            <span data-vide={min ? undefined : ""} style={{ height: `${(min / max) * 100}%` }} />
          </span>
          <span className="initiale texte-doux">{INITIALES[(jour - (minutes.length - 1 - i) + 14) % 7]}</span>
        </span>
      ))}
    </span>
  );
}

/** Courbe qui remplit la carte, avec son nom et sa dernière valeur ; rien s'il manque des données. */
function courbe(nom: string, valeurs: (number | null)[], ecrire: (v: number) => string, cible?: number) {
  const connues = valeurs.filter((v) => v !== null);
  if (connues.length < 2) return null;
  return (
    <div key={nom} className="courbe-carte">
      <p className="flex items-baseline gap-2">
        <span className="texte-doux min-w-0 flex-1 truncate">{nom}</span>
        <span className="flex-none font-semibold tabular-nums">{ecrire(connues.at(-1)!)}</span>
      </p>
      <MiniCourbe valeurs={valeurs} cible={cible} etiree />
    </div>
  );
}

const decimale = (v: number, unite: string) => `${v.toLocaleString("fr-FR", { maximumFractionDigits: 1 })} ${unite}`;
const temps = (v: number) => duree(Math.round(v));
const dans = (jours: number) => (jours < 0 ? "en retard" : jours === 0 ? "aujourd'hui" : jours === 1 ? "demain" : `${jours} j`);
const euros = (centimes: number) => `${Math.round(centimes / 100).toLocaleString("fr-FR")} €`;

/** Chiffre clé, précision et liste ou graphe d'un onglet ; `{}` si ses données manquent. */
export function contenuOnglet(slug: string, { accueil, bilan, pilote, jour, objectifs }: DonneesOnglets): ContenuOnglet {
  switch (slug) {
    case "ecole": {
      if (!accueil) return {};
      const aRendre = accueil.devoirs.filter((d) => d.important);
      const retard = aRendre.filter((d) => d.jours_restants < 0).length;
      const lignes = aRendre.length ? aRendre : accueil.devoirs.filter((d) => d.jours_restants >= 0); // sinon, les révisions
      return {
        valeur: aRendre.length ? `${aRendre.length} à rendre` : "À jour",
        detail: retard ? `dont ${retard} en retard` : aRendre.length ? "rien en retard" : "rien à rendre",
        corps: lignes.length > 0 && <Lignes nom="Prochaines échéances" lignes={lignes.slice(0, 10).map((d) => ({ cle: d.id, texte: d.titre, fin: dans(d.jours_restants), alerte: d.jours_restants < 0 }))} />,
      };
    }
    case "pilote": {
      if (!pilote?.resume.parcours_total) return {};
      const { parcours_fait: fait, parcours_total: total } = pilote.resume;
      const proches = pilote.programmes.filter((p) => p.jours_restants !== null && p.jours_restants >= 0).sort((a, b) => a.jours_restants! - b.jours_restants!);
      return {
        valeur: `${fait}/${total}`,
        detail: "étapes du parcours",
        corps: (
          <>
            <Barre part={fait / total} libelle={`${fait} étapes sur ${total}`} />
            {proches.length > 0 && <Lignes nom="Prochaines dates limites" lignes={proches.slice(0, 5).map((p) => ({ cle: p.id, texte: p.nom, fin: dans(p.jours_restants!) }))} />}
          </>
        ),
      };
    }
    case "sport": {
      if (!accueil) return {};
      const n = accueil.sport.seances_7j ?? 0;
      return {
        valeur: n ? `${n} séance${n > 1 ? "s" : ""}` : "Repos",
        detail: "sur 7 jours",
        corps: (
          <Carrousel compact libelle="Tendances sport, poids et sommeil">
            {bilan && <Semaine nom="Sport des 7 derniers jours" minutes={bilan.serie.slice(-7).map((p) => p.sport_min ?? 0)} dernier={bilan.fin} />}
            {courbe("Poids, 14 jours", accueil.sport.courbe.map((p) => p.poids_kg), (v) => decimale(v, "kg"))}
            {courbe("Sommeil, 14 jours", accueil.sport.courbe.map((p) => p.sommeil_min), temps)}
            {accueil.sport.phrases.length > 0 && <Lignes nom="Tendances sport" lignes={accueil.sport.phrases.slice(0, 4).map((p) => ({ cle: p, texte: p }))} />}
          </Carrousel>
        ),
      };
    }
    case "finances": {
      if (!bilan) return {};
      const b = bilan.budget;
      const projets = b.projets.filter((p) => p.cible_centimes > 0 && p.couvert_centimes < p.cible_centimes);
      return {
        valeur: euros(b.depense_totale_centimes),
        detail: b.revenus_centimes ? `dépensés ce mois, sur ${euros(b.revenus_centimes)} de revenus` : "dépensés ce mois",
        corps: projets.length > 0 && (
          <Lignes
            nom="Projets d'épargne"
            lignes={projets.slice(0, 5).map((p) => ({ cle: p.nom, texte: p.nom, fin: `${Math.floor((p.couvert_centimes / p.cible_centimes) * 100)} %`, part: p.couvert_centimes / p.cible_centimes }))}
          />
        ),
      };
    }
    case "bilan": {
      if (!bilan) return {};
      return {
        valeur: duree(bilan.totaux.focus_min),
        detail: "de travail en 7 jours",
        corps: (
          <Carrousel compact libelle="Travail et sommeil de la semaine">
            <Semaine nom="Travail des 7 derniers jours" minutes={bilan.serie.slice(-7).map((p) => p.focus_min ?? 0)} dernier={bilan.fin} />
            {courbe("Sommeil", bilan.serie.map((p) => p.sommeil_min), temps)}
          </Carrousel>
        ),
      };
    }
    case "concentration": {
      if (!accueil || !jour) return {};
      return {
        valeur: duree(accueil.concentration.aujourdhui_min),
        detail: "aujourd'hui",
        corps: (
          <Carrousel compact libelle="Concentration des derniers jours">
            {courbe("14 jours", accueil.concentration.serie_14j, temps)}
            <Semaine nom="Concentration des 7 derniers jours" minutes={accueil.concentration.serie_14j.slice(-7)} dernier={jour.date} />
          </Carrousel>
        ),
      };
    }
    case "objectifs": {
      if (!objectifs) return {};
      const retard = objectifs.filter((o) => o.etat !== "ok").length;
      return {
        valeur: objectifs.length ? `${objectifs.length} actif${objectifs.length > 1 ? "s" : ""}` : "Aucun",
        detail: retard ? `${retard} en retard` : objectifs.length ? "tous en bonne voie" : "crée ton premier objectif",
        corps: objectifs.length > 0 && (
          <Carrousel compact libelle="Avancement des objectifs">
            <Lignes nom="Tous les objectifs" lignes={objectifs.slice(0, 8).map((o) => ({ cle: o.id, texte: o.titre, fin: `${Math.round(o.avancement * 100)} %`, alerte: o.etat !== "ok", part: o.avancement }))} />
            {objectifs.map(({ titre, mesure: m }) => m && courbe(titre, m.serie.map((p) => p.valeur), (v) => (m.unite === "min" ? temps(v) : decimale(v, m.unite)), m.cible))}
          </Carrousel>
        ),
      };
    }
    case "projet-perso": {
      if (!accueil) return {};
      const { faites, total, prochaines } = accueil.nlh_todo;
      return {
        valeur: `${faites}/${total}`,
        detail: "tâches NLH faites",
        corps: (
          <>
            <Barre part={total ? faites / total : 0} libelle={`${faites} tâches NLH faites sur ${total}`} />
            {prochaines.length > 0 && <Lignes nom="Prochaines tâches NLH" lignes={prochaines.map((t) => ({ cle: t.id, texte: t.libelle, coche: false }))} />}
          </>
        ),
      };
    }
    case "journal": {
      if (!jour) return {};
      const { fait, total } = jour.progression;
      const champs = [...jour.champs].sort((a, b) => Number(a.rempli) - Number(b.rempli)); // ce qui reste d'abord
      return {
        valeur: `${fait}/${total}`,
        detail: fait < total ? "champs remplis" : "journée complète",
        corps: <Lignes nom="Champs du jour" lignes={champs.map((c) => ({ cle: c.cle, texte: c.libelle.replace(/^(le |la |les |l')/, ""), coche: c.rempli }))} />,
      };
    }
    default:
      return {};
  }
}

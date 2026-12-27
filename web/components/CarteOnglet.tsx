import type { ReactNode } from "react";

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
 * Carte d'une page sur l'accueil : nom, chiffre clé, précision, puis un petit graphe ou une
 * liste poussés en bas. Le lien (nom, valeur, détail) est étiré sur toute la carte ; le contenu reste
 * en dehors. Sans donnée (lecture en cours ou en erreur) : le résumé de la page.
 */
export default function CarteOnglet({ slug, taille, valeur, detail, corps, part = 1 }: ContenuOnglet & { slug: string; taille: Taille; part?: number }) {
  const page = PAGES.find((p) => p.slug === slug)!;
  return (
    <section data-onglet={slug} data-taille={taille} className="carte-onglet verre" style={{ flexGrow: part }}>
      <LienAnime href={`/${slug}`} direction={page.cote} className="lien-etire flex min-w-0 flex-col">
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

function Barre({ part, libelle }: { part: number; libelle: string }) {
  return (
    <span role="img" aria-label={libelle} className="block h-2 overflow-hidden rounded-full bg-[var(--bord-survol)]">
      <span className="block h-full rounded-full bg-[var(--accent)]" style={{ width: `${Math.max(0, Math.min(1, part)) * 100}%` }} />
    </span>
  );
}

/** Lignes « texte ……… date » d'une carte. */
export function Lignes({ nom, lignes }: { nom: string; lignes: { cle: string | number; texte: string; fin: string; alerte?: boolean }[] }) {
  return (
    <ul aria-label={nom} className="flex flex-col gap-1.5 text-sm">
      {lignes.map((l) => (
        <li key={l.cle} className="flex justify-between gap-3">
          <span className="truncate font-semibold">{l.texte}</span>
          <span className="flex-none tabular-nums" style={{ color: l.alerte ? "var(--alerte)" : "var(--texte-doux)" }}>
            {l.fin}
          </span>
        </li>
      ))}
    </ul>
  );
}

const dans = (jours: number) => (jours < 0 ? "en retard" : jours === 0 ? "aujourd'hui" : jours === 1 ? "demain" : `${jours} j`);

/** Chiffre clé, précision et petit graphe d'un onglet ; `{}` si ses données manquent. */
export function contenuOnglet(slug: string, { accueil, bilan, pilote, jour, objectifs }: DonneesOnglets): ContenuOnglet {
  switch (slug) {
    case "ecole": {
      if (!accueil) return {};
      const aRendre = accueil.devoirs.filter((d) => d.important);
      const retard = aRendre.filter((d) => d.jours_restants < 0).length;
      return {
        valeur: aRendre.length ? `${aRendre.length} à rendre` : "À jour",
        detail: retard ? `dont ${retard} en retard` : aRendre.length ? "rien en retard" : "rien à rendre",
        corps: aRendre.length > 0 && <Lignes nom="Prochaines échéances" lignes={aRendre.slice(0, 3).map((d) => ({ cle: d.id, texte: d.titre, fin: dans(d.jours_restants), alerte: d.jours_restants < 0 }))} />,
      };
    }
    case "pilote": {
      if (!pilote?.resume.parcours_total) return {};
      const { parcours_fait: fait, parcours_total: total } = pilote.resume;
      const proche = pilote.programmes.filter((p) => p.jours_restants !== null && p.jours_restants >= 0).sort((a, b) => a.jours_restants! - b.jours_restants!)[0];
      return {
        valeur: `${fait}/${total}`,
        detail: "étapes du parcours",
        corps: (
          <span className="flex flex-col gap-2">
            {proche && <Lignes nom="Prochaine date limite" lignes={[{ cle: proche.id, texte: proche.nom, fin: dans(proche.jours_restants!) }]} />}
            <Barre part={fait / total} libelle={`${fait} étapes sur ${total}`} />
          </span>
        ),
      };
    }
    case "sport": {
      if (!accueil) return {};
      const n = accueil.sport.seances_7j ?? 0;
      const jours = bilan?.serie.slice(-7).map((p) => p.sport_min) ?? [];
      const max = Math.max(...jours, 1);
      return {
        valeur: n ? `${n} séance${n > 1 ? "s" : ""}` : "Repos",
        detail: "sur 7 jours",
        corps: jours.length > 0 && (
          <span role="img" aria-label="Minutes de sport des 7 derniers jours" className="flex h-9 items-end gap-1.5">
            {jours.map((min, i) => (
              <span key={i} className="flex-1 rounded-[3px]" style={{ height: min ? `${Math.max(15, (min / max) * 100)}%` : "8%", background: min ? "var(--accent)" : "var(--bord-survol)" }} />
            ))}
          </span>
        ),
      };
    }
    case "finances": {
      if (!bilan) return {};
      const b = bilan.budget;
      const projet = b.projets.find((p) => p.cible_centimes > 0 && p.couvert_centimes < p.cible_centimes);
      if (!projet) return { valeur: `${Math.round(b.depense_totale_centimes / 100).toLocaleString("fr-FR")} €`, detail: "dépensés ce mois" };
      const part = projet.couvert_centimes / projet.cible_centimes;
      return { valeur: `${Math.floor(part * 100)} %`, detail: `mis de côté : ${projet.nom}`, corps: <Barre part={part} libelle={`${Math.floor(part * 100)} % du projet ${projet.nom}`} /> };
    }
    case "bilan": {
      if (!bilan) return {};
      const [ici, avant] = [bilan.totaux.focus_min, bilan.precedent.focus_min];
      const ecart = avant ? Math.round(((ici - avant) / avant) * 100) : null;
      return {
        valeur: ecart === null ? duree(ici) : `${ecart > 0 ? "+" : ecart < 0 ? "−" : ""}${Math.abs(ecart)} %`,
        detail: "de travail en 7 jours",
        corps: <MiniCourbe valeurs={bilan.serie.map((p) => p.focus_min)} />,
      };
    }
    case "concentration": {
      if (!accueil) return {};
      return { valeur: duree(accueil.concentration.aujourdhui_min), detail: "aujourd'hui", corps: <MiniCourbe valeurs={accueil.concentration.serie_14j} /> };
    }
    case "objectifs": {
      if (!objectifs) return {};
      const retard = objectifs.filter((o) => o.etat !== "ok").length;
      return {
        valeur: objectifs.length ? `${objectifs.length} actif${objectifs.length > 1 ? "s" : ""}` : "Aucun",
        detail: retard ? `${retard} en retard` : objectifs.length ? "tous en bonne voie" : "crée ton premier objectif",
        corps: objectifs.length > 0 && <Lignes nom="Avancement des objectifs" lignes={objectifs.slice(0, 4).map((o) => ({ cle: o.id, texte: o.titre, fin: `${Math.round(o.avancement * 100)} %`, alerte: o.etat !== "ok" }))} />,
      };
    }
    case "projet-perso": {
      if (!accueil) return {};
      const { faites, total, prochaines } = accueil.nlh_todo;
      return {
        valeur: `${faites}/${total}`,
        detail: prochaines[0] ? `NLH, ensuite : ${prochaines[0].libelle}` : "tâches NLH faites",
        corps: <Barre part={total ? faites / total : 0} libelle={`${faites} tâches NLH faites sur ${total}`} />,
      };
    }
    case "journal": {
      if (!jour) return {};
      const { fait, total } = jour.progression;
      return {
        valeur: `${fait}/${total}`,
        detail: fait < total ? `reste : ${jour.champs.filter((c) => !c.rempli).map((c) => c.libelle.replace(/^(le |la |les |l')/, "")).join(", ")}` : "journée complète",
        corps: <Barre part={total ? fait / total : 0} libelle={`${fait} champs sur ${total} remplis`} />,
      };
    }
    default:
      return {};
  }
}

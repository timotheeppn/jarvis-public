import type { ReactNode } from "react";

import MiniCourbe from "@/components/MiniCourbe";
import { isoJour } from "@/lib/ecran";
import type { Bilan, Aujourdhui, CartesAccueil, EtatMemoire, EtatSavoirs, EtatSemaine, EtatSysteme, Objectif, TableauBudget, TableauPilote } from "@/lib/types";

/** Données des aperçus de la vue 2 ; chacune peut manquer (API en erreur) : la carte garde alors son résumé. */
export type Apercus = {
  finances: TableauBudget | null;
  bilan: Bilan | null;
  memoire: EtatMemoire | null;
  semaine: EtatSemaine | null;
  pilote: TableauPilote | null;
  systeme: EtatSysteme | null;
  cours: EtatSavoirs | null;
  jour: Aujourdhui | null;
  objectifs: Objectif[] | null; // actifs
  accueil: CartesAccueil | null;
};

const euros = (centimes: number) =>
  new Intl.NumberFormat("fr-FR", { style: "currency", currency: "EUR", maximumFractionDigits: 0 }).format(centimes / 100);
const duree = (min: number) => (min >= 60 ? `${Math.floor(min / 60)} h ${String(Math.round(min % 60)).padStart(2, "0")}` : `${Math.round(min)} min`);
const pluriel = (n: number, mot: string) => `${n} ${mot}${n > 1 ? "s" : ""}`;

/** Barre d'avancement fine, avec son texte accessible. */
function Barre({ part, libelle, alerte = false }: { part: number; libelle: string; alerte?: boolean }) {
  const pct = Math.max(0, Math.min(100, Math.round(part * 100)));
  return (
    <span role="img" aria-label={libelle} className="block h-1.5 overflow-hidden rounded-full bg-[var(--bord-verre)]">
      <span className="block h-full rounded-full" style={{ width: `${pct}%`, background: alerte ? "var(--alerte)" : "var(--accent)" }} />
    </span>
  );
}

/** Chiffre clé (gros, à chasse fixe) et sa précision. */
function Chiffre({ valeur, detail, couleur }: { valeur: string; detail?: string; couleur?: string }) {
  return (
    <span className="flex min-w-0 flex-wrap items-baseline gap-x-2">
      <span className="valeur truncate text-[clamp(1.1rem,1.5vw,1.9rem)] font-extrabold tabular-nums" style={couleur ? { color: couleur } : undefined}>
        {valeur}
      </span>
      {detail && <span className="texte-doux text-xs 2xl:text-sm">{detail}</span>}
    </span>
  );
}

// « jarvis-20261201-011500.db » → « 1 déc., 01:15 »
const dateSauvegarde = (nom: string) => {
  const m = /(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})/.exec(nom);
  if (!m) return nom;
  const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5]));
  return new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "UTC" }).format(d);
};

/**
 * Aperçu d'une page dans sa grande carte de la vue 2 : un chiffre clé, puis une petite courbe,
 * une barre ou une courte liste. Rien d'interactif (toute la carte est le lien). `null` : pas
 * d'aperçu (données absentes), la carte montre son résumé.
 */
export default function ApercuPage({ slug, a, maintenant }: { slug: string; a: Apercus; maintenant: Date }): ReactNode {
  switch (slug) {
    case "journal": {
      const p = a.jour?.progression;
      if (!p) return null;
      return (
        <>
          <Chiffre valeur={`${p.fait}/${p.total} champs`} detail={p.total > p.fait ? `${p.total - p.fait} à remplir` : "journée complète"} />
          <Barre part={p.total ? p.fait / p.total : 0} libelle={`${p.fait} champs sur ${p.total} remplis`} />
        </>
      );
    }
    case "objectifs": {
      const o = a.objectifs;
      if (!o) return null;
      const retard = o.filter((x) => x.etat !== "ok").length;
      return (
        <>
          <Chiffre valeur={o.length ? `${o.length} actif${o.length > 1 ? "s" : ""}` : "Aucun"} detail={retard ? `${retard} en retard` : o.length ? "tous en bonne voie" : undefined} />
          {o[0] && <span className="texte-doux truncate text-xs">{`${o[0].titre} : ${Math.round(o[0].avancement * 100)} %`}</span>}
        </>
      );
    }
    case "projet-perso": {
      const t = a.accueil?.nlh_todo;
      if (!t) return null;
      return (
        <>
          <Chiffre valeur={`NLH ${t.faites}/${t.total}`} detail="tâches faites" />
          <Barre part={t.total ? t.faites / t.total : 0} libelle={`${t.faites} tâches faites sur ${t.total}`} />
          {t.prochaines[0] && <span className="texte-doux truncate text-xs">{t.prochaines[0].libelle}</span>}
        </>
      );
    }
    case "cours": {
      const c = a.cours;
      if (!c || c.racines.length === 0) return null;
      const derniere = c.racines.map((r) => r.parcouru_le).filter(Boolean).sort()[0];
      const absents = c.racines.filter((r) => !r.present).map((r) => r.nom);
      return (
        <>
          <Chiffre valeur={pluriel(c.total, "fichier")} detail={c.en_cours ? "lecture en cours…" : c.racines.map((r) => r.nom).join(" · ")} />
          <span className="texte-doux text-xs">
            {absents.length ? `Débranché : ${absents.join(", ")}` : derniere ? `À jour du ${new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(`${derniere.slice(0, 10)}T00:00:00Z`))}` : "Pas encore lus : ouvre Cours et appuie sur Actualiser."}
          </span>
        </>
      );
    }
    case "finances": {
      const f = a.finances;
      if (!f) return null;
      const part = f.revenus_centimes ? f.depense_totale_centimes / f.revenus_centimes : 0;
      return (
        <>
          <Chiffre valeur={euros(f.depense_totale_centimes)} detail={f.revenus_centimes ? `dépensés sur ${euros(f.revenus_centimes)} de revenus` : "dépensés ce mois"} />
          <Barre part={part} alerte={part > 1} libelle={`${Math.round(part * 100)} % des revenus du mois dépensés`} />
          <span className="texte-doux text-xs">
            {pluriel(f.jours_restants, "jour")} restant{f.jours_restants > 1 ? "s" : ""} · épargne {euros(f.epargne_centimes)}
          </span>
        </>
      );
    }
    case "memoire": {
      const m = a.memoire;
      if (!m) return null;
      const retenus = [...m.faits, ...m.methodes].filter((x) => x.statut === "active").length;
      const attente = m.faits.length + m.methodes.length - retenus + m.proposees.length;
      return (
        <>
          <Chiffre valeur={`${retenus} retenu${retenus > 1 ? "s" : ""}`} detail={`${pluriel(m.reglages.length, "règle")} à ta main`} />
          <span className="texte-doux text-xs">{attente ? `${attente} à valider` : "Rien à valider."}</span>
        </>
      );
    }
    case "bilan": {
      const b = a.bilan;
      if (!b) return null;
      const ecart = b.totaux.focus_min - b.precedent.focus_min;
      return (
        <>
          <Chiffre
            valeur={duree(b.totaux.focus_min)}
            detail={`de concentration sur 7 j${b.precedent.focus_min || b.totaux.focus_min ? ` · ${ecart >= 0 ? "▲" : "▼"} ${duree(Math.abs(ecart))}` : ""}`}
          />
          <MiniCourbe valeurs={b.serie.map((p) => p.focus_min)} hauteur={52} />
        </>
      );
    }
    case "revue": {
      const s = a.semaine;
      if (!s) return null;
      const priorites = s.priorites.filter((p) => p.texte.trim()); // les cases vides ne comptent pas
      const faites = priorites.filter((p) => p.fait).length;
      return (
        <>
          <Chiffre
            valeur={s.revue.faite ? "Revue faite" : s.revue.due ? "Revue à faire" : priorites.length ? `${faites}/${priorites.length} priorité${priorites.length > 1 ? "s" : ""}` : "Pas de priorités"}
            couleur={s.revue.due && !s.revue.faite ? "var(--attention)" : undefined}
            detail={s.modes.find((m) => m.code === s.mode)?.libelle}
          />
          {priorites.length > 0 ? (
            <ul className="flex flex-col gap-0.5 text-xs" aria-label="Priorités de la semaine">
              {priorites.slice(0, 3).map((p, i) => (
                <li key={i} className={`truncate ${p.fait ? "texte-doux line-through" : ""}`}>
                  <span aria-hidden>{p.fait ? "☑" : "☐"}</span> {p.texte}
                  <span className="sr-only">{p.fait ? " : faite" : " : à faire"}</span>
                </li>
              ))}
            </ul>
          ) : (
            <span className="texte-doux text-xs">Aucune priorité fixée : à choisir dimanche.</span>
          )}
        </>
      );
    }
    case "pilote": {
      const p = a.pilote;
      if (!p) return null;
      const r = p.resume;
      const proche = p.programmes
        .filter((x) => x.date_limite && x.date_limite >= isoJour(maintenant))
        .sort((x, y) => x.date_limite!.localeCompare(y.date_limite!))[0];
      return (
        <>
          <Chiffre valeur={pluriel(r.actifs, "programme")} detail={`actif${r.actifs > 1 ? "s" : ""} sur ${r.programmes}`} />
          <Barre part={r.parcours_total ? r.parcours_fait / r.parcours_total : 0} libelle={`Parcours : ${r.parcours_fait} étapes faites sur ${r.parcours_total}`} />
          <span className="texte-doux truncate text-xs">
            Parcours {r.parcours_fait}/{r.parcours_total}
            {proche ? ` · prochaine date limite : ${proche.nom}` : ""}
          </span>
        </>
      );
    }
    case "systeme": {
      const s = a.systeme;
      if (!s) return null;
      const saine = s.base.integrite === "ok" && s.base.version === s.base.version_attendue;
      const derniere = s.sauvegardes.liste[0];
      return (
        <>
          <Chiffre valeur={saine ? "En bonne santé" : "À vérifier"} couleur={saine ? "var(--ok)" : "var(--alerte)"} detail={`base v${s.base.version} · ${s.base.taille_ko} Ko`} />
          <span className="texte-doux text-xs">{derniere ? `Dernière sauvegarde : ${dateSauvegarde(derniere.nom)}` : "Aucune sauvegarde : à faire depuis Système."}</span>
        </>
      );
    }
    case "personnalisation":
      // Les trois couleurs de Jarvis, en pastilles ; le choix actuel vit dans le navigateur.
      return (
          <span className="flex items-center gap-2" role="img" aria-label="Couleurs disponibles : lavande, ambre, sauge">
            {["#7c84ea", "#d4a373", "#84a98c"].map((c) => (
              <span key={c} className="h-6 w-6 rounded-full border border-[var(--bord-verre)]" style={{ background: c }} />
            ))}
            <span className="ml-1 h-6 w-12 overflow-hidden rounded-full border border-[var(--bord-verre)]" aria-hidden>
              <span className="inline-block h-full w-1/2 bg-[#fafafa]" />
              <span className="inline-block h-full w-1/2 bg-[#0e0e10]" />
            </span>
          </span>
      );
    default:
      return null;
  }
}

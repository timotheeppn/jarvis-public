import Link from "next/link";
import type { ReactNode } from "react";

import BoutonDiscussion from "@/components/BoutonDiscussion";
import { LienAnime } from "@/components/Liens";
import ListeTachesTableau from "@/components/ListeTachesTableau";
import MiniCourbe from "@/components/MiniCourbe";
import PlanDuJour from "@/components/PlanDuJour";
import TitreJour from "@/components/TitreJour";
import { pagesMasquees } from "@/lib/api";
import { PAGES } from "@/lib/pages";
import type { Aujourdhui, CartesAccueil, Evenement, Objectif, Tache } from "@/lib/types";

const duree = (min: number) => (min >= 60 ? `${Math.floor(min / 60)} h ${String(min % 60).padStart(2, "0")}` : `${min} min`);
const pluriel = (n: number, mot: string) => `${n} ${mot}${n > 1 ? "s" : ""}`;
const heure = (iso: string) => iso.slice(11, 16);
const jourDe = (iso: string) => iso.slice(0, 10);
const plusJours = (iso: string, n: number) => new Date(Date.parse(`${iso}T00:00:00Z`) + n * 86400000).toISOString().slice(0, 10);
// Pages sans carte sur l'accueil : les 8 grandes cartes de la vue du bas (CartesPages).
export const AUTRES = ["cours", "finances", "logs", "bilan", "revue", "pilote", "systeme", "personnalisation"];

/** Titre de section : un mot, un compteur discret, un filet dessous (pas de cadre). */
function Section({ titre, compte, action, children }: { titre: string; compte?: number; action?: ReactNode; children: ReactNode }) {
  return (
    <section className="flex min-h-0 min-w-0 flex-col gap-1">
      <h2 className="flex min-h-11 items-center gap-2 border-b border-[var(--bord-verre)] text-sm font-bold">
        {titre}
        {compte !== undefined && <span className="texte-doux valeur font-normal tabular-nums">{compte}</span>}
        {action && <span className="ml-auto">{action}</span>}
      </h2>
      {children}
    </section>
  );
}

function Mois({ jour, marques }: { jour: string; marques: Set<string> }) {
  const [a, m] = jour.split("-").map(Number);
  const premier = new Date(Date.UTC(a, m - 1, 1));
  const decalage = (premier.getUTCDay() + 6) % 7; // lundi en premier
  const nb = new Date(Date.UTC(a, m, 0)).getUTCDate();
  const cases = [...Array(decalage).fill(null), ...Array.from({ length: nb }, (_, i) => i + 1)];
  const nom = new Intl.DateTimeFormat("fr-FR", { month: "long", year: "numeric", timeZone: "UTC" }).format(premier);
  return (
    <Section titre={nom.charAt(0).toUpperCase() + nom.slice(1)}>
      <div className="grid grid-cols-7 text-center text-xs" role="grid" aria-label={`Calendrier de ${nom}`}>
        {["L", "M", "M", "J", "V", "S", "D"].map((j, i) => (
          <span key={i} className="texte-doux py-1" aria-hidden>
            {j}
          </span>
        ))}
        {cases.map((d, i) => {
          if (d === null) return <span key={`v${i}`} />;
          const iso = `${a}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
          const actif = iso === jour;
          return (
            <Link
              key={iso}
              href={`/agenda?date=${iso}`}
              aria-label={`${d}${marques.has(iso) ? ", quelque chose de prévu" : ""}`}
              aria-current={actif ? "date" : undefined}
              className={`valeur relative mx-auto grid h-11 w-11 place-items-center rounded-lg tabular-nums ${actif ? "bg-[var(--accent)] font-bold text-[var(--sur-accent)]" : "hover:bg-[var(--bord-verre)]"}`}
            >
              {d}
              {marques.has(iso) && (
                <span aria-hidden className={`absolute bottom-1 h-1 w-1 rounded-full ${actif ? "bg-[var(--sur-accent)]" : "bg-[var(--accent)]"}`} />
              )}
            </Link>
          );
        })}
      </div>
    </Section>
  );
}

/** Un domaine en une ligne compacte : nom, chiffre clé, petit graphe ; toute la case mène à la page. */

/** Barre fine d'avancement (décorative : le texte à côté dit déjà la valeur). */
function Barre({ part }: { part: number }) {
  return (
    <span aria-hidden className="block h-1 overflow-hidden rounded-full bg-[var(--bord-verre)]">
      <span className="block h-full rounded-full bg-[var(--accent)]" style={{ width: `${Math.round(Math.max(0, Math.min(1, part)) * 100)}%` }} />
    </span>
  );
}

/** Un domaine dans la barre latérale : nom, chiffre clé, petit graphe ; toute la case mène à la page. */
async function Domaine({ slug, valeur, detail, children }: { slug: string; valeur: string; detail?: string; children?: ReactNode }) {
  if ((await pagesMasquees()).includes(slug)) return null; // page cachée (onboarding)
  const page = PAGES.find((p) => p.slug === slug)!;
  return (
    <LienAnime
      href={`/${slug}`}
      direction={page.cote}
      aria-label={`${page.titre} : ${valeur}`}
      className="flex min-h-11 min-w-0 flex-col gap-1 rounded-xl px-3 py-2.5 transition-colors hover:bg-[var(--bord-verre)]"
    >
      <span className="texte-doux text-[0.7rem] font-bold tracking-widest uppercase">{page.titre}</span>
      <span className="valeur truncate text-lg font-extrabold tabular-nums">{valeur}</span>
      {detail && <span className="texte-doux truncate text-xs">{detail}</span>}
      {children}
    </LienAnime>
  );
}

/** Pastille de résumé de l'en-tête (« 4 en retard »…), colorée si elle demande de l'attention. */
function Pastille({ children, couleur }: { children: ReactNode; couleur?: string }) {
  return (
    <span
      className="valeur inline-flex min-h-7 items-center rounded-full border border-[var(--bord-verre)] px-3 text-xs font-semibold tabular-nums"
      style={couleur ? { color: couleur, borderColor: "currentColor" } : undefined}
    >
      {children}
    </span>
  );
}

/**
 * Accueil « Tableau de bord » (au choix dans Personnalisation : il remplace la nébuleuse), inspiré
 * de Second Brain. À gauche, une barre latérale avec les six domaines de l'accueil Jarvis (chiffre
 * clé et petit graphe) et « Parler à Jarvis ». À droite, la date et un résumé en pastilles, puis
 * trois colonnes : échéances groupées (en retard, aujourd'hui, cette semaine, plus tard), tâches
 * sans date, et le mois avec les rendez-vous et le plan du jour. Sur grand écran en paysage, il
 * tient sur un écran (chaque colonne défile seule) : c'est la vue 1 de DeuxVues. Sur téléphone,
 * tout s'empile, les domaines en dernier.
 */
export default function TableauDeBord({
  jour,
  taches,
  evenements,
  cartes,
  objectifs,
  aujourdhui,
}: {
  jour: string;
  taches: Tache[];
  evenements: Evenement[];
  cartes: CartesAccueil;
  objectifs: Objectif[];
  aujourdhui: Aujourdhui;
}) {
  const ouvertes = taches.filter((t) => t.statut === "todo" || t.statut === "en_cours");
  const echeances = ouvertes
    .filter((t) => t.date_echeance)
    .sort((x, y) => x.date_echeance!.localeCompare(y.date_echeance!) || (x.priorite ?? 3) - (y.priorite ?? 3));
  const sansDate = ouvertes.filter((t) => !t.date_echeance).sort((x, y) => (x.priorite ?? 3) - (y.priorite ?? 3));
  const dans7 = plusJours(jour, 7);
  const groupes: [string, Tache[], string?][] = [
    ["En retard", echeances.filter((t) => t.date_echeance! < jour), "var(--alerte)"],
    ["Aujourd'hui", echeances.filter((t) => t.date_echeance === jour), "var(--attention)"],
    ["Cette semaine", echeances.filter((t) => t.date_echeance! > jour && t.date_echeance! <= dans7)],
    ["Plus tard", echeances.filter((t) => t.date_echeance! > dans7)],
  ];
  const retard = groupes[0][1].length;
  // Rendez-vous du jour, hors sessions du planificateur (affichées par le plan du jour)
  const rdv = evenements.filter((e) => jourDe(e.debut) === jour && !e.titre.startsWith("▸"));
  const sessions = evenements.filter((e) => jourDe(e.debut) === jour && e.titre.startsWith("▸")).length;
  const marques = new Set([...evenements.map((e) => jourDe(e.debut)), ...echeances.map((t) => t.date_echeance!)]);
  const conc = cartes.concentration;
  const todo = cartes.nlh_todo;
  const objRetard = objectifs.filter((o) => o.etat !== "ok").length;
  const p = aujourdhui.progression;
  const seances = aujourdhui.journal?.seances ?? [];

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-[15rem_minmax(0,1fr)] hud:h-[calc(100dvh-2rem-var(--zone-haut)-var(--zone-bas))] 2xl:grid-cols-[17rem_minmax(0,1fr)]">
      {/* Barre latérale : les six domaines (dernière sur téléphone, à gauche dès la tablette) */}
      <aside className="order-last flex min-h-0 flex-col gap-3 lg:order-first lg:border-r lg:border-[var(--bord-verre)] lg:pt-12 lg:pr-4">
        <nav aria-label="Domaines" className="grid min-h-0 grid-cols-2 gap-1 sm:grid-cols-3 lg:flex lg:flex-col lg:overflow-y-auto">
          <Domaine slug="concentration" valeur={duree(conc.aujourdhui_min)} detail={`moyenne ${duree(Math.round(conc.moyenne_7j_min))} / jour`}>
            <MiniCourbe valeurs={conc.serie_14j} hauteur={26} />
          </Domaine>
          <Domaine
            slug="sport"
            valeur={cartes.sport.seances_7j ? `${pluriel(cartes.sport.seances_7j, "séance")} / 7 j` : "Repos"}
            detail={seances.length ? `Aujourd'hui : ${seances.map((x) => x.categorie).join(", ")}` : undefined}
          >
            <MiniCourbe valeurs={cartes.sport.courbe.map((x) => x.poids_kg)} hauteur={26} couleur="var(--ok)" />
          </Domaine>
          <Domaine
            slug="ecole"
            valeur={cartes.devoirs.length ? `${cartes.devoirs.length} à rendre` : "Rien à rendre"}
            detail={cartes.devoirs[0] ? `Prochain : ${cartes.devoirs[0].titre}` : undefined}
          />
          <Domaine
            slug="objectifs"
            valeur={objectifs.length ? pluriel(objectifs.length, "actif") : "Aucun"}
            detail={objectifs.length ? (objRetard ? `${objRetard} en retard` : "Tous en bonne voie") : "Crée ton premier objectif"}
          >
            {objectifs.length > 0 && <Barre part={objectifs.reduce((s, o) => s + o.avancement, 0) / objectifs.length} />}
          </Domaine>
          <Domaine slug="projet-perso" valeur={`NLH ${todo.faites}/${todo.total}`} detail={todo.prochaines[0]?.libelle}>
            <Barre part={todo.total ? todo.faites / todo.total : 0} />
          </Domaine>
          <Domaine slug="journal" valeur={`${p.fait}/${p.total} champs`} detail={p.total - p.fait ? `${p.total - p.fait} à remplir` : "Journée complète"}>
            <Barre part={p.total ? p.fait / p.total : 0} />
          </Domaine>
        </nav>
        <div className="mt-auto">
          <BoutonDiscussion suggestions={aujourdhui.messages} />
        </div>
      </aside>

      <div className="flex min-h-0 min-w-0 flex-col gap-6">
        <header className="flex flex-col gap-2">
          <TitreJour titre="Aujourd'hui" date={jour} />
          <p className="flex flex-wrap gap-2" aria-label="Résumé du jour">
            <Pastille>{pluriel(ouvertes.length, "tâche")} ouverte{ouvertes.length > 1 ? "s" : ""}</Pastille>
            {retard > 0 && <Pastille couleur="var(--alerte)">{retard} en retard</Pastille>}
            <Pastille>{rdv.length ? `${rdv.length} rendez-vous` : "Aucun rendez-vous"}</Pastille>
            {sessions > 0 && <Pastille>{pluriel(sessions, "session")} prévue{sessions > 1 ? "s" : ""}</Pastille>}
            <Pastille couleur={p.fait < p.total ? "var(--attention)" : "var(--ok)"}>
              Journal {p.fait}/{p.total}
            </Pastille>
          </p>
        </header>

        <div className="grid min-h-0 flex-1 grid-cols-1 gap-8 lg:grid-cols-3 lg:gap-6">
          <Section titre="Échéances" compte={echeances.length}>
            <div className="flex min-h-0 flex-col gap-2 overflow-y-auto [&>*]:shrink-0">
              {echeances.length === 0 && <p className="texte-doux py-3 text-sm">Aucune échéance. Tranquille.</p>}
              {groupes
                .filter(([, l]) => l.length)
                .map(([nom, liste, couleur]) => (
                  <div key={nom} className="flex flex-col">
                    <h3 className="pt-1 pb-0.5 text-[0.65rem] font-bold tracking-widest uppercase" style={{ color: couleur ?? "var(--texte-doux)" }}>
                      {nom} <span className="valeur tabular-nums">{liste.length}</span>
                    </h3>
                    <ListeTachesTableau taches={liste} jour={jour} vide="" />
                  </div>
                ))}
            </div>
          </Section>
          <Section titre="À faire" compte={sansDate.length} action={<Link href="/agenda" className="texte-doux inline-flex min-h-11 items-center text-xs font-semibold hover:underline">Tout voir</Link>}>
            <div className="min-h-0 overflow-y-auto">
              <ListeTachesTableau taches={sansDate} jour={jour} vide="Rien sans date. Ajoute une tâche dans la note du jour ou à Jarvis." />
            </div>
          </Section>
          <div className="flex min-h-0 min-w-0 flex-col gap-6 overflow-y-auto [&>*]:shrink-0">
            <Mois jour={jour} marques={marques} />
            {rdv.length > 0 && (
              <Section titre="Rendez-vous" compte={rdv.length}>
                <ul className="flex flex-col">
                  {rdv.map((e) => (
                    <li key={e.uid} className="flex min-h-11 items-center gap-3 px-1 text-[0.8125rem] pointer-fine:min-h-8">
                      <span className="valeur texte-doux w-12 shrink-0 tabular-nums">{e.journee ? "jour" : heure(e.debut)}</span>
                      <span className="truncate">{e.titre}</span>
                    </li>
                  ))}
                </ul>
              </Section>
            )}
            {/* Plan du jour : sessions placées par le planificateur, avec son propre titre et le bouton Planifier */}
            <PlanDuJour jour={jour} epure />
          </div>
        </div>
      </div>
    </div>
  );
}

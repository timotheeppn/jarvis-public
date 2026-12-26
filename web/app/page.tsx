import { cookies } from "next/headers";
import Link from "next/link";
import { type ReactNode, Suspense } from "react";

import ApiAbsente from "@/components/ApiAbsente";
import CoeurJarvis from "@/components/CoeurJarvis";
import DeuxVues from "@/components/DeuxVues";
import AjoutConcentration from "@/components/AjoutConcentration";
import Carrousel from "@/components/Carrousel";
import TitreJour from "@/components/TitreJour";
import { LienAnime } from "@/components/Liens";
import Meteo from "@/components/Meteo";
import MiniCourbe from "@/components/MiniCourbe";
import CartesPages from "@/components/CartesPages";
import TableauDeBord from "@/components/TableauDeBord";
import type { Donnees } from "@/components/Journee";
import { COOKIE_ACCUEIL } from "@/lib/accueil";
import { ApiIndisponible, apiJarvis, pagesMasquees } from "@/lib/api";
import { dateChoisie, formatDate } from "@/lib/dates";
import { instantDe } from "@/lib/ecran";
import { PAGES } from "@/lib/pages";
import type {
  Aujourdhui,
  Bilan,
  CartesAccueil,
  EtatSemaine,
  EtatSavoirs,
  EtatSysteme,
  EtatMemoire,
  ListeObjectifs,
  Objectif,
  PlanJour,
  ReponseMinuteur,
  TableauBudget,
  TableauPilote,
  Tache,
} from "@/lib/types";

export const dynamic = "force-dynamic";

const duree = (min: number | null | undefined) =>
  min === null || min === undefined
    ? "—"
    : min >= 60
      ? `${Math.floor(min / 60)} h ${String(min % 60).padStart(2, "0")}`
      : `${min} min`;

const jourCourt = (iso: string) =>
  new Intl.DateTimeFormat("fr-FR", {
    weekday: "short",
    day: "numeric",
    month: "short",
    timeZone: "UTC",
  }).format(new Date(`${iso}T00:00:00Z`));

/**
 * Domaine d'une colonne latérale (sans cadre). L'en-tête (titre, chiffre clé, détail) est le lien vers
 * la page ; son nom accessible est son texte visible (titre, valeur, détail : WCAG 2.5.3) ; le contenu en dessous (carrousel,
 * listes, formulaire) reste hors du lien, car un bouton ne peut pas être dans un lien.
 */
async function Onglet({
  slug,
  valeur,
  detail,
  href,
  children,
}: {
  slug: string;
  valeur: string;
  detail?: string;
  href?: string;
  children?: ReactNode;
}) {
  if ((await pagesMasquees()).includes(slug)) return null; // page cachée (onboarding)
  const page = PAGES.find((p) => p.slug === slug)!;
  return (
    // Sans cartes : ni fond ni bordure, du texte et de petits graphes posés sur le fond.
    // Toute la zone est cliquable (lien étiré, globals.css) ; même taille pour les six domaines.
    <section className="onglet-libre relative flex h-full min-h-0 w-full flex-col gap-2 overflow-hidden rounded-2xl px-4 py-3">
      <LienAnime
        href={href ?? `/${slug}`}
        direction={page.cote}
        className="lien-etire group flex flex-col gap-1"
      >
        <span className="truncate text-xs font-bold tracking-widest uppercase texte-doux">
          {page.titre}
        </span>
        <span className="sr-only"> : </span>
        <span className="valeur truncate text-3xl font-extrabold tracking-tight tabular-nums">
          {valeur}
        </span>
        {detail && (
          <span className="texte-doux line-clamp-2 text-xs">
            <span className="sr-only"> · </span>
            {detail}
          </span>
        )}
      </LienAnime>
      {children && (
        <div className="contenu flex min-h-0 flex-col gap-2">{children}</div>
      )}
    </section>
  );
}

// Une diapositive « objectif » : titre, valeur et cible en clair, puis courbe ou barre.
function DiapoObjectif({ o }: { o: Objectif }) {
  const m = o.mesure;
  const fmt = (v: number) =>
    m && m.unite === "min"
      ? duree(Math.round(v))
      : `${Math.round(v * 10) / 10} ${m?.unite ?? ""}`;
  const phrase = m
    ? m.valeur === null
      ? "Pas encore de donnée sur 7 jours."
      : `${fmt(m.valeur)} ${m.code === "seances_semaine" ? "sur 7 jours" : "en moyenne"} · cible ${m.sens === "max" ? "≤" : "≥"} ${fmt(m.cible)}`
    : `${o.nb_faites}/${o.nb_taches} tâche${o.nb_taches > 1 ? "s" : ""}${o.date_cible ? ` · pour le ${jourCourt(o.date_cible)}` : ""}`;
  return (
    <div className="flex h-full flex-col gap-1">
      <p className="flex items-baseline justify-between gap-2 text-sm">
        <span className="truncate font-semibold">{o.titre}</span>
        <span
          className="valeur shrink-0 font-bold tabular-nums"
          style={o.etat !== "ok" ? { color: "var(--attention)" } : undefined}
        >
          {Math.round(o.avancement * 100)} %
        </span>
      </p>
      <p className="texte-doux text-xs">{phrase}</p>
      {m ? (
        <MiniCourbe valeurs={m.serie.map((p) => p.valeur)} cible={m.cible} />
      ) : (
        <span
          className="mt-1 block h-1.5 overflow-hidden rounded-full bg-[var(--bord-verre)]"
          aria-hidden
        >
          <span
            className="barre block h-full rounded-full bg-[var(--accent)]"
            style={{ width: `${Math.round(o.avancement * 100)}%` }}
          />
        </span>
      )}
    </div>
  );
}

const ou = <T,>(chemin: string) => apiJarvis<T>(chemin).catch(() => null);
const SANS_APERCUS = { finances: null, bilan: null, memoire: null, semaine: null, pilote: null, systeme: null, cours: null };

/** Les 8 grandes cartes avec leurs aperçus, lus à part (Système prend ~0,5 s) : l'accueil
 * s'affiche sans les attendre, les cartes montrent leur résumé puis leur aperçu. */
async function CartesBas() {
  const [finances, bilan, memoire, semaine, pilote, systeme, cours] = await Promise.all([
    ou<TableauBudget>("finances"),
    ou<Bilan>("bilan?periode=semaine"),
    ou<EtatMemoire>("memoire"),
    ou<EtatSemaine>("semaine"),
    ou<TableauPilote>("pilote"),
    ou<EtatSysteme>("systeme"),
    ou<{ etat: EtatSavoirs }>("savoirs").then((t) => t?.etat ?? null),
  ]);
  return <CartesPages apercus={{ finances, bilan, memoire, semaine, pilote, systeme, cours }} />;
}

type Props = { searchParams: Promise<{ date?: string }> };

/**
 * Page d'accueil (un seul écran) : trois cartes-onglets de chaque côté, Jarvis au centre.
 * Rendu serveur à chaque requête (`force-dynamic`) : les chiffres clés reflètent toujours la
 * base. Les proportions (nombre d'or, part du chat) sont dans `globals.css`, pas ici.
 */
export default async function PageAujourdhui({ searchParams }: Props) {
  const { date } = await searchParams;
  const choisie = dateChoisie(date);
  let jour: Aujourdhui;
  let objectifs: ListeObjectifs["objectifs"];
  let cartes: CartesAccueil;
  let tableau: ReactNode = null;
  try {
    let liste: ListeObjectifs;
    [jour, liste, cartes] = await Promise.all([
      apiJarvis<Aujourdhui>(
        choisie ? `aujourdhui?date=${choisie}` : "aujourdhui",
      ),
      apiJarvis<ListeObjectifs>("objectifs"),
      apiJarvis<CartesAccueil>("accueil"),
    ]);
    objectifs = liste.objectifs.filter((o) => o.statut === "actif");
    // Aujourd'hui seulement : deux vues (DeuxVues, au défilement sur PC et iPad en paysage). En
    // haut, Jarvis et sa nébuleuse, ou le tableau de bord (visuel choisi dans Personnalisation) ;
    // en bas, les 8 grandes cartes avec leurs aperçus. Pour un autre jour, l'accueil Jarvis seul.
    if (!choisie) {
      const seul = (await cookies()).get(COOKIE_ACCUEIL)?.value === "tableau";
      const cartesBas = (
        <Suspense fallback={<CartesPages apercus={SANS_APERCUS} />}>
          <CartesBas />
        </Suspense>
      );
      if (seul) {
        // Tableau de bord : ce qui est rapide est lu ici ; l'agenda (~0,7 s) arrive juste après,
        // lu par le navigateur (useJournee), pour ne pas retarder l'affichage.
        const [taches, plan, minuteur, semaine] = await Promise.all([
          ou<{ taches: Tache[] }>("taches"),
          ou<PlanJour>(`plan?date=${jour.date}`),
          ou<ReponseMinuteur>("minuteur"),
          ou<EtatSemaine>("semaine"),
        ]);
        const lus = { taches, plan, minuteur, semaine, objectifs: liste, accueil: cartes };
        const donnees = Object.fromEntries(Object.entries(lus).filter(([, v]) => v !== null)) as Donnees;
        return (
          <DeuxVues
            haut={<TableauDeBord donnees={donnees} instant={{ ...instantDe(new Date()), jour: jour.date }} aujourdhui={jour} masquees={await pagesMasquees()} />}
            bas={cartesBas}
          />
        );
      }
      tableau = cartesBas;
    }
  } catch (e) {
    if (e instanceof ApiIndisponible) return <ApiAbsente detail={e.message} />;
    throw e;
  }
  const j = jour.journal;
  const seances = j?.seances ?? [];
  const reste = jour.progression.total - jour.progression.fait;
  const conc = cartes.concentration;
  const tendance =
    conc.moyenne_7j_min === 0 && conc.aujourdhui_min === 0
      ? "Pas encore de concentration notée"
      : Math.abs(conc.ecart_min) < 1
        ? `Comme ta moyenne (${duree(Math.round(conc.moyenne_7j_min))} par jour)`
        : `${conc.ecart_min > 0 ? "▲" : "▼"} ${duree(Math.round(Math.abs(conc.ecart_min)))} ${conc.ecart_min > 0 ? "de plus" : "de moins"} que ta moyenne sur 7 jours`;
  const todo = cartes.nlh_todo;
  const aRendre = cartes.devoirs.filter((d) => d.important);
  const jarvis = (
    <>
      {/* Trois mises en page (globals.css) : téléphone (une colonne), tablette (cercle et discussion
          côte à côte, cartes en 3 × 2), HUD (un seul écran, cartes de part et d'autre de Jarvis). */}
      <div className="hud grid grid-cols-[minmax(0,1fr)] gap-4 hud:h-[calc(100dvh-2rem-var(--zone-haut)-var(--zone-bas))]">
        {/* Centre : Jarvis seul */}
        <div className="hud-centre grid grid-cols-1 min-w-0 gap-4 hud:col-start-2 hud:row-start-1">
          <header className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
            <div className="flex min-w-0 items-center gap-3">
              <TitreJour
                titre={choisie ? "Ma journée" : "Aujourd'hui"}
                date={jour.date}
              />
              {/* La date n'apparaît que pour un autre jour que celui d'aujourd'hui */}
              {choisie && (
                <p className="texte-doux truncate text-sm font-semibold first-letter:uppercase">
                  {formatDate(jour.date)}
                </p>
              )}
            </div>
            {!choisie && <Meteo />}
            {/* Changer de jour : clic sur le titre (TitreJour) ; ici, seulement le retour au jour même. */}
            {choisie && (
              <Link
                className="bouton pilule compact !px-3 text-sm font-semibold"
                href="/"
              >
                Revenir à aujourd&apos;hui
              </Link>
            )}
          </header>
          <CoeurJarvis suggestions={jour.messages} />
        </div>

        {/* Colonne gauche : 3 onglets égaux */}
        <nav
          aria-label="Domaines de gauche"
          className="hud-cote grid grid-cols-1 gap-4 sm:grid-cols-3 hud:col-start-1 hud:row-start-1"
        >
          <Onglet
            slug="concentration"
            valeur={duree(conc.aujourdhui_min)}
            detail={tendance}
          >
            <MiniCourbe valeurs={conc.serie_14j} />
            <AjoutConcentration dateDefaut={jour.date} />
          </Onglet>
          <Onglet
            slug="sport"
            valeur={
              cartes.sport.seances_7j
                ? `${cartes.sport.seances_7j} séance${cartes.sport.seances_7j > 1 ? "s" : ""} / 7 j`
                : "Repos"
            }
            detail={
              seances.length
                ? `Aujourd'hui : ${seances.map((x) => x.categorie).join(", ")}`
                : j?.sans_sport
                  ? "Aujourd'hui : repos (pas de sport)"
                  : undefined
            }
          >
            <Carrousel libelle="Tendances sport, poids et sommeil">
              <ul
                className="flex h-full flex-col gap-1 text-xs"
                aria-label="Tendances sport"
              >
                {cartes.sport.phrases.slice(0, 4).map((p) => (
                  <li key={p}>{p}</li>
                ))}
              </ul>
              <div className="flex h-full flex-col gap-1">
                <p className="texte-doux text-xs">Poids, 14 jours</p>
                <MiniCourbe
                  valeurs={cartes.sport.courbe.map((p) => p.poids_kg)}
                />
              </div>
              <div className="flex h-full flex-col gap-1">
                <p className="texte-doux text-xs">Sommeil, 14 jours</p>
                <MiniCourbe
                  valeurs={cartes.sport.courbe.map((p) => p.sommeil_min)}
                  couleur="var(--ok)"
                />
              </div>
            </Carrousel>
          </Onglet>
          <Onglet
            slug="ecole"
            valeur={
              aRendre.length
                ? `${aRendre.length} à rendre`
                : "Rien à rendre"
            }
            detail={
              aRendre[0]
                ? `Prochain : ${aRendre[0].titre}`
                : undefined
            }
          >
            {aRendre.length > 0 && (
              <ul
                className="flex min-h-0 flex-col gap-1 overflow-hidden text-xs"
                aria-label="Devoirs, du plus proche au plus lointain"
              >
                {aRendre.slice(0, 5).map((d) => (
                  <li key={d.id} className="flex justify-between gap-2">
                    <span className="truncate">{d.titre}</span>
                    <span
                      className="shrink-0 tabular-nums"
                      style={{
                        color:
                          d.jours_restants < 0
                            ? "var(--alerte)"
                            : d.jours_restants <= 1
                              ? "var(--attention)"
                              : "var(--texte-doux)",
                      }}
                    >
                      {d.jours_restants < 0
                        ? "en retard"
                        : d.jours_restants === 0
                          ? "aujourd'hui"
                          : d.jours_restants === 1
                            ? "demain"
                            : jourCourt(d.date)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </Onglet>
        </nav>

        {/* Colonne droite : 3 onglets égaux, alignés sur ceux de gauche */}
        <nav
          aria-label="Domaines de droite"
          className="hud-cote grid grid-cols-1 gap-4 sm:grid-cols-3 hud:col-start-3 hud:row-start-1"
        >
          <Onglet
            slug="objectifs"
            valeur={
              objectifs.length
                ? `${objectifs.length} actif${objectifs.length > 1 ? "s" : ""}`
                : "Aucun"
            }
            detail={
              objectifs.length
                ? objectifs.some((o) => o.etat !== "ok")
                  ? `${objectifs.filter((o) => o.etat !== "ok").length} en retard`
                  : "Tous en bonne voie"
                : "Crée ton premier objectif"
            }
          >
            {objectifs.length > 0 && (
              <Carrousel libelle="Avancement des objectifs">
                {objectifs.map((o) => (
                  <DiapoObjectif key={o.id} o={o} />
                ))}
              </Carrousel>
            )}
          </Onglet>
          <Onglet
            slug="projet-perso"
            valeur={`NLH ${todo.faites}/${todo.total}`}
            detail={
              j?.nlh_pct != null
                ? `Avancement ${j.nlh_pct} %`
                : "Tâches de la boutique faites"
            }
          >
            <span
              className="block h-1.5 shrink-0 overflow-hidden rounded-full bg-[var(--bord-verre)]"
              aria-hidden
            >
              <span
                className="barre block h-full rounded-full bg-[var(--accent)]"
                style={{
                  width: `${todo.total ? (100 * todo.faites) / todo.total : 0}%`,
                }}
              />
            </span>
            <ul
              className="flex min-h-0 flex-col gap-1 overflow-hidden text-xs"
              aria-label="Prochaines tâches NLH"
            >
              {todo.prochaines.map((t) => (
                <li key={t.id} className="flex gap-2">
                  <span aria-hidden className="texte-doux">
                    ○
                  </span>
                  <span className="line-clamp-1">{t.libelle}</span>
                </li>
              ))}
            </ul>
          </Onglet>
          <Onglet
            slug="journal"
            href={choisie ? `/journal?date=${choisie}` : "/journal"}
            valeur={`${jour.progression.fait}/${jour.progression.total} champs`}
            detail={
              reste > 0
                ? `${reste} champ${reste > 1 ? "s" : ""} à remplir`
                : "Journée complète"
            }
          >
            <span
              className="block h-1.5 shrink-0 overflow-hidden rounded-full bg-[var(--bord-verre)]"
              role="img"
              aria-label={`${jour.progression.fait} champs sur ${jour.progression.total} remplis`}
            >
              <span
                className="barre block h-full rounded-full bg-[var(--accent)]"
                style={{
                  width: `${jour.progression.total ? (100 * jour.progression.fait) / jour.progression.total : 0}%`,
                }}
              />
            </span>
            <ul
              className="grid grid-cols-2 gap-x-3 gap-y-1 text-xs"
              aria-label="Champs du jour"
            >
              {jour.champs.map((c) => (
                <li key={c.cle} className="flex items-center gap-1.5">
                  <span
                    aria-hidden
                    style={{
                      color: c.rempli ? "var(--ok)" : "var(--texte-doux)",
                    }}
                  >
                    {c.rempli ? "☑" : "☐"}
                  </span>
                  <span className={c.rempli ? "" : "texte-doux"}>
                    {c.libelle.replace(/^(le |la |les |l')/, "")}
                  </span>
                  <span className="sr-only">
                    {c.rempli ? " : rempli" : " : à remplir"}
                  </span>
                </li>
              ))}
            </ul>
          </Onglet>
        </nav>
      </div>
    </>
  );
  // Aujourd'hui : Jarvis puis, sur PC et iPad en paysage, les 8 grandes cartes (deux vues distinctes)
  return tableau ? <DeuxVues haut={jarvis} bas={tableau} /> : <div className="flex flex-col">{jarvis}</div>;
}

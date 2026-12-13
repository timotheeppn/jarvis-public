"use client";

import { Check, Pause, Play, Square } from "lucide-react";
import { type MouseEvent, useCallback, useEffect, useState } from "react";

import { appel, envoyer, ErreurApi } from "@/lib/client";
import type {
  AgendaEvenements,
  EtatSemaine,
  CartesAccueil,
  ListeObjectifs,
  PlanJour,
  ReponseMinuteur,
  Tache,
} from "@/lib/types";

/**
 * Bande du ScreenPad (1920 × 515, sous l'écran principal) : ce qu'on lit d'un coup d'œil.
 * En cours / ensuite · minuteur · tâches du jour · jauges des objectifs · échéances à venir
 * (celles du jour sont dans les tâches), et une
 * rangée de raccourcis. Tout tient sans défiler ; rafraîchi chaque minute, sans animation.
 * Les raccourcis demandent au PC d'ouvrir la page dans le navigateur habituel, sur l'écran
 * principal (POST ecran/ouvrir) : ouverte par la bande, elle arriverait par-dessus elle.
 */

type Donnees = {
  semaine: EtatSemaine | null;
  taches: Tache[];
  plan: PlanJour | null;
  agenda: AgendaEvenements | null;
  objectifs: ListeObjectifs | null;
  accueil: CartesAccueil | null;
  minuteur: ReponseMinuteur | null;
};
type Moment = { titre: string; debut: string; fin: string; rdv: boolean };

const RAFRAICHIR_MS = 60_000;
const pad = (n: number) => String(n).padStart(2, "0");
const isoJour = (d: Date) =>
  `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const hm = (d: Date) => `${pad(d.getHours())}:${pad(d.getMinutes())}`;
const minutes = (h: string) =>
  Number(h.slice(0, 2)) * 60 + Number(h.slice(3, 5));

/** 65 → « 1 h 05 », 40 → « 40 min ». */
export const duree = (min: number) => {
  const m = Math.max(0, Math.round(min));
  return m >= 60 ? `${Math.floor(m / 60)} h ${pad(m % 60)}` : `${m} min`;
};

/** Sessions du plan et rendez-vous du jour, triés ; les sessions renvoyées aussi par l'agenda
 * (uid `jarvis-plan-…`) ne sont comptées qu'une fois. */
export const momentsDuJour = (
  plan: PlanJour | null,
  agenda: AgendaEvenements | null,
): Moment[] =>
  [
    ...(plan?.creneaux ?? []).map((c) => ({
      titre: c.titre,
      debut: c.debut,
      fin: c.fin,
      rdv: false,
    })),
    ...(agenda?.evenements ?? [])
      .filter((e) => !e.journee && !e.uid.startsWith("jarvis-plan-"))
      .map((e) => ({
        titre: e.titre,
        debut: e.debut.slice(11, 16),
        fin: e.fin.slice(11, 16),
        rdv: true,
      })),
  ].sort((a, b) => a.debut.localeCompare(b.debut));

/** Tâches ouvertes à faire aujourd'hui (en retard comprises), puis les urgentes sans date. */
export const tachesDuJour = (taches: Tache[], jour: string) =>
  taches
    .filter((t) => t.statut === "todo" || t.statut === "en_cours")
    .filter((t) =>
      t.date_echeance
        ? t.date_echeance.slice(0, 10) <= jour
        : (t.priorite ?? 3) === 1,
    )
    .sort(
      (a, b) =>
        (a.priorite ?? 3) - (b.priorite ?? 3) ||
        (a.date_echeance ?? "9").localeCompare(b.date_echeance ?? "9"),
    )
    .slice(0, 5);

const valeurMesure = (v: number | null, unite: string) =>
  v === null
    ? "—"
    : unite === "min"
      ? duree(v)
      : `${Math.round(v * 10) / 10}${unite ? ` ${unite}` : ""}`;

const echeance = (j: number) => (j === 1 ? "demain" : `J-${j}`);

function Colonne({
  titre,
  children,
  id,
}: {
  titre: string;
  children: React.ReactNode;
  id: string;
}) {
  return (
    <section
      aria-labelledby={id}
      className="flex min-h-0 flex-col gap-2 overflow-hidden px-3 py-2"
    >
      <h2
        id={id}
        className="texte-doux text-xs font-bold tracking-widest uppercase"
      >
        {titre}
      </h2>
      {children}
    </section>
  );
}

export default function EcranVue() {
  const [d, setD] = useState<Donnees | null>(null);
  const [maintenant, setMaintenant] = useState(() => new Date());
  const [erreur, setErreur] = useState<string | null>(null);

  const charger = useCallback(async () => {
    const jour = isoJour(new Date());
    const lendemain = isoJour(new Date(Date.now() + 86_400_000));
    const ou = <T,>(p: Promise<T>) => p.catch(() => null);
    const [t, plan, agenda, objectifs, accueil, minuteur, semaine] =
      await Promise.all([
        ou(appel<{ taches: Tache[] }>("taches")),
        ou(appel<PlanJour>(`plan?date=${jour}`)),
        ou(
          appel<AgendaEvenements>(
            `agenda/evenements?debut=${jour}&fin=${lendemain}`,
          ),
        ),
        ou(appel<ListeObjectifs>("objectifs")),
        ou(appel<CartesAccueil>("accueil")),
        ou(appel<ReponseMinuteur>("minuteur")),
        ou(appel<EtatSemaine>("semaine")),
      ]);
    setErreur(t === null && objectifs === null ? "L'API ne répond pas." : null);
    setD({
      semaine,
      taches: t?.taches ?? [],
      plan,
      agenda,
      objectifs,
      accueil,
      minuteur,
    });
  }, []);

  useEffect(() => {
    void charger();
    const donnees = setInterval(() => void charger(), RAFRAICHIR_MS);
    const horloge = setInterval(() => setMaintenant(new Date()), 1000);
    const retour = () =>
      document.visibilityState === "visible" && void charger();
    document.addEventListener("visibilitychange", retour);
    return () => {
      clearInterval(donnees);
      clearInterval(horloge);
      document.removeEventListener("visibilitychange", retour);
    };
  }, [charger]);

  const agir = async (action: () => Promise<unknown>) => {
    try {
      await action();
      setErreur(null);
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : "Action impossible.");
    }
    await charger();
  };

  // Le lien reste un vrai lien (clic du milieu, clavier) ; un toucher passe par le PC.
  const ouvrir = (page: string) => (e: MouseEvent) => {
    e.preventDefault();
    void agir(() => envoyer("ecran/ouvrir", "POST", { page }));
  };

  const jour = isoJour(maintenant);
  const minute = minutes(hm(maintenant));
  const moments = d ? momentsDuJour(d.plan, d.agenda) : [];
  const enCours = moments.find(
    (m) => minutes(m.debut) <= minute && minute < minutes(m.fin),
  );
  const suivants = moments.filter((m) => minutes(m.debut) > minute).slice(0, 2);
  const taches = d ? tachesDuJour(d.taches, jour) : [];
  const mesures = (d?.objectifs?.objectifs ?? []).filter(
    (o) => o.statut === "actif" && o.mesure,
  );
  const echeances = (d?.accueil?.devoirs ?? [])
    .filter((x) => x.jours_restants > 0)
    .slice(0, 5);

  const sem = d?.semaine ?? null;
  const m = d?.minuteur?.minuteur;
  const chrono = d?.minuteur?.concentration.active;
  const reste =
    m?.fin_phase && (m.phase === "travail" || m.phase === "pause")
      ? Math.max(
          0,
          Math.round(
            (new Date(m.fin_phase).getTime() - maintenant.getTime()) / 1000,
          ),
        )
      : (m?.reste_s ?? null);
  const ecoule = chrono
    ? Math.round(
        (maintenant.getTime() - new Date(chrono.debut).getTime()) / 1000,
      )
    : null;
  const affichage = (s: number) => `${pad(Math.floor(s / 60))}:${pad(s % 60)}`;

  return (
    <div className="fixed inset-0 z-40 grid grid-rows-[minmax(0,1fr)_auto] gap-3 overflow-auto bg-[var(--fond-1)] p-3">
      <h1 className="sr-only">Jarvis, écran du jour</h1>
      <div className="grid min-h-0 grid-cols-1 gap-3 md:grid-cols-[1.15fr_0.9fr_1.4fr_1fr_1fr]">
        <Colonne titre="Maintenant" id="ecran-maintenant">
          {enCours ? (
            <p className="text-base">
              <span className="font-semibold">{enCours.titre}</span>
              <span className="texte-doux block">
                reste {duree(minutes(enCours.fin) - minute)}
              </span>
            </p>
          ) : (
            <p className="texte-doux text-base">Rien de prévu en ce moment.</p>
          )}
          <ul className="flex flex-col gap-1 text-base" aria-label="Ensuite">
            {suivants.map((s) => (
              <li key={`${s.debut}-${s.titre}`} className="truncate">
                <span className="font-semibold">{s.debut}</span>{" "}
                {s.rdv ? "📍 " : ""}
                {s.titre}{" "}
                <span className="texte-doux">
                  · dans {duree(minutes(s.debut) - minute)}
                </span>
              </li>
            ))}
          </ul>
        </Colonne>

        <Colonne
          titre={
            chrono
              ? "Chrono"
              : m && m.phase !== "inactif"
                ? `Minuteur · ${m.phase}`
                : "Concentration"
          }
          id="ecran-minuteur"
        >
          <p
            className="text-6xl leading-none font-extrabold tabular-nums"
            aria-live="off"
          >
            {ecoule !== null
              ? affichage(ecoule)
              : reste !== null
                ? affichage(reste)
                : "25:00"}
          </p>
          <p className="texte-doux text-sm">
            {d?.minuteur
              ? `${d.minuteur.concentration.total_min} min aujourd'hui`
              : ""}
          </p>
          <div className="mt-auto flex flex-wrap gap-2">
            {!chrono && (!m || m.phase === "inactif" || m.phase === "pret") && (
              <button
                type="button"
                className="bouton bouton-principal inline-flex items-center gap-2"
                onClick={() =>
                  agir(() => envoyer("minuteur/demarrer", "POST", {}))
                }
              >
                <Play aria-hidden size={18} /> 25 min
              </button>
            )}
            {m && (m.phase === "travail" || m.phase === "pause") && (
              <button
                type="button"
                className="bouton inline-flex items-center gap-2"
                onClick={() => agir(() => envoyer("minuteur/pause", "POST"))}
              >
                <Pause aria-hidden size={18} /> Pause
              </button>
            )}
            {m?.phase === "suspendu" && (
              <button
                type="button"
                className="bouton inline-flex items-center gap-2"
                onClick={() =>
                  agir(() => envoyer("minuteur/reprendre", "POST"))
                }
              >
                <Play aria-hidden size={18} /> Reprendre
              </button>
            )}
            {m && m.phase !== "inactif" && (
              <button
                type="button"
                className="bouton inline-flex items-center gap-2"
                onClick={() => agir(() => envoyer("minuteur/arreter", "POST"))}
              >
                <Square aria-hidden size={18} /> Arrêter
              </button>
            )}
          </div>
        </Colonne>

        <Colonne titre="Tâches du jour" id="ecran-taches">
          {taches.length === 0 ? (
            <p className="texte-doux text-base">
              Rien d&apos;urgent aujourd&apos;hui.
            </p>
          ) : (
            <ul className="flex min-h-0 flex-col gap-1">
              {taches.map((t) => (
                <li key={t.id}>
                  <button
                    type="button"
                    className="flex min-h-11 w-full items-center gap-3 rounded-lg px-2 text-left hover:bg-[var(--verre-fort)]"
                    onClick={() =>
                      agir(() =>
                        envoyer(`taches/${t.id}`, "PATCH", { fait: true }),
                      )
                    }
                    aria-label={`Cocher : ${t.titre}`}
                  >
                    <span className="grid size-6 flex-none place-items-center rounded-full border-2 border-[var(--texte-doux)]">
                      <Check aria-hidden size={14} className="opacity-0" />
                    </span>
                    <span className="truncate text-lg">{t.titre}</span>
                    {t.date_echeance && t.date_echeance.slice(0, 10) < jour && (
                      <span className="flex-none text-sm text-[var(--alerte)]">
                        en retard
                      </span>
                    )}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Colonne>

        <Colonne
          titre={
            sem
              ? `Semaine · ${sem.modes.find((x) => x.code === sem.mode)?.libelle}`
              : "Objectifs"
          }
          id="ecran-objectifs"
        >
          {sem && sem.priorites.some((p) => p.texte) && (
            <ul
              className="flex flex-col gap-1 text-base"
              aria-label="Priorités de la semaine"
            >
              {sem.priorites.map((p, i) =>
                p.texte ? (
                  <li key={i}>
                    <button
                      type="button"
                      className="flex min-h-11 w-full items-center gap-2 text-left"
                      aria-pressed={p.fait}
                      onClick={() =>
                        agir(() =>
                          envoyer(`semaine/${sem.semaine}`, "PUT", {
                            faits: sem.priorites.map((q, j) =>
                              j === i ? !q.fait : q.fait,
                            ),
                          }),
                        )
                      }
                    >
                      <span aria-hidden>{p.fait ? "✅" : "⬜"}</span>
                      <span
                        className={`truncate ${p.fait ? "texte-doux line-through" : ""}`}
                      >
                        {p.texte}
                      </span>
                    </button>
                  </li>
                ) : null,
              )}
            </ul>
          )}
          <ul className="flex flex-col gap-3">
            {mesures.map((o) => {
              const me = o.mesure!;
              return (
                <li key={o.id} className="text-base">
                  <span className="flex justify-between gap-2">
                    <span className="truncate">{me.libelle}</span>
                    <span className="font-semibold whitespace-nowrap">
                      {valeurMesure(me.valeur, me.unite)}{" "}
                      <span className="texte-doux">
                        / {valeurMesure(me.cible, me.unite)}
                      </span>
                    </span>
                  </span>
                  <span
                    className="mt-1.5 block h-2.5 rounded-full bg-[var(--verre-fort)]"
                    role="img"
                    aria-label={`${Math.round(me.avancement * 100)} %`}
                  >
                    <span
                      className="block h-2.5 rounded-full"
                      style={{
                        width: `${Math.min(100, me.avancement * 100)}%`,
                        background:
                          o.etat === "ok" ? "var(--ok)" : "var(--attention)",
                      }}
                    />
                  </span>
                </li>
              );
            })}
          </ul>
        </Colonne>

        <Colonne titre="Échéances" id="ecran-echeances">
          {echeances.length === 0 ? (
            <p className="texte-doux text-base">Aucune échéance.</p>
          ) : (
            <ul className="flex flex-col gap-2.5 text-base">
              {echeances.map((e) => (
                <li key={e.id} className="flex items-baseline gap-2">
                  <span
                    className={`w-16 flex-none font-bold ${e.jours_restants <= 2 ? "text-[var(--alerte)]" : ""}`}
                  >
                    {echeance(e.jours_restants)}
                  </span>
                  <span className="truncate">{e.titre}</span>
                </li>
              ))}
            </ul>
          )}
        </Colonne>
      </div>

      <nav
        aria-label="Raccourcis"
        className="ecran-raccourcis flex flex-wrap items-center gap-2"
      >
        {sem?.revue.due && (
          <a
            className="bouton bouton-principal inline-flex items-center gap-2"
            href="/revue"
            onClick={ouvrir("/revue")}
          >
            Revue du dimanche
          </a>
        )}
        <a
          className="bouton inline-flex items-center gap-2"
          href="/note"
          onClick={ouvrir("/note")}
        >
          Note du jour
        </a>
        <a
          className="bouton inline-flex items-center gap-2"
          href="/"
          onClick={ouvrir("/")}
        >
          Parler à Jarvis
        </a>
        <button
          type="button"
          className="bouton inline-flex items-center gap-2"
          onClick={() => agir(() => envoyer("plan", "POST"))}
        >
          Planifier ma journée
        </button>
        <a
          className="bouton inline-flex items-center gap-2"
          href="/concentration"
          onClick={ouvrir("/concentration")}
        >
          Concentration
        </a>
        <a
          className="bouton inline-flex items-center gap-2"
          href="/objectifs"
          onClick={ouvrir("/objectifs")}
        >
          Objectifs
        </a>
        {erreur && (
          <p role="status" className="ml-auto text-sm text-[var(--alerte)]">
            {erreur}
          </p>
        )}
      </nav>
    </div>
  );
}

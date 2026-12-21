"use client";

import { Check } from "lucide-react";
import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";

import { appel, envoyer, ErreurApi } from "@/lib/client";
import { aVenir, bornes, decouper, duree, heure, instantDe, isoJour, type Instant, type Moment, momentsDuJour, trierTaches } from "@/lib/ecran";
import type { AgendaEvenements, CartesAccueil, EtatSemaine, ListeObjectifs, PlanJour, ReponseMinuteur, Tache } from "@/lib/types";

/**
 * La journée en direct, partagée par la bande du ScreenPad (EcranVue) et l'accueil « Tableau de
 * bord » (TableauDeBord) : `useJournee` lit, rafraîchit et agit (cocher, reporter, planifier, avec
 * « Annuler ») ; Maintenant, AFaire, Suivi, Ruban et Statut l'affichent. Chaque vue ne fait que la
 * mise en page.
 */

export type Donnees = {
  taches?: { taches: Tache[] };
  plan?: PlanJour;
  agenda?: AgendaEvenements;
  objectifs?: ListeObjectifs;
  accueil?: CartesAccueil;
  semaine?: EtatSemaine;
  minuteur?: ReponseMinuteur; // état de départ de ChronoVue, qui se tient ensuite à jour tout seul
};
type Message = { texte: string; erreur?: boolean; annuler?: () => Promise<unknown> };

const RAFRAICHIR_MS = 60_000;
const REESSAYER_MS = 10_000;
const MESSAGE_MS = 7_000;

const valeurMesure = (v: number | null, unite: string) =>
  v === null ? "—" : unite === "min" ? duree(v) : `${Math.round(v * 10) / 10}${unite ? ` ${unite}` : ""}`;

/** Deux vues d'une même colonne, au choix (« Aujourd'hui | En retard »). */
function Choix({ nom, options, valeur, changer }: { nom: string; options: [string, ReactNode][]; valeur: string; changer: (v: string) => void }) {
  return (
    <div role="group" aria-label={nom} className="segment ecran-choix flex-none self-start">
      {options.map(([cle, libelle]) => (
        <button key={cle} type="button" aria-pressed={valeur === cle} onClick={() => changer(cle)}>
          {libelle}
        </button>
      ))}
    </div>
  );
}

/** Titre d'une section du tableau de bord, souligné d'un filet ; ses commandes à droite. */
export function TitreSection({ titre, children }: { titre: string; children?: ReactNode }) {
  return (
    <div className="titre-section">
      <h2>{titre}</h2>
      {children}
    </div>
  );
}

const Rond = () => (
  <span aria-hidden className="rond">
    <Check size={15} strokeWidth={3} />
  </span>
);

const Matiere = ({ uv }: { uv: string | null }) => uv && <span className="flex-none font-mono text-sm font-semibold text-[var(--accent)]">{uv}</span>;

/** La journée à l'échelle : sessions pleines, rendez-vous cernés, passé estompé, repère de l'instant. */
export function Ruban({ moments, minute }: { moments: Moment[]; minute: number }) {
  const [debut, fin] = bornes(moments, minute);
  const pct = (m: number) => `${(m / (fin - debut)) * 100}%`;
  const heures = Array.from({ length: (fin - debut) / 60 + 1 }, (_, i) => debut / 60 + i);
  const deuxRangs = moments.some((m) => m.rang === 1);
  return (
    <section aria-label="Ma journée" className="ecran-ruban">
      <ol className="relative h-12">
        {moments.map((m) => {
          const { uv, texte } = decouper(m.titre);
          return (
            <li
              key={`${m.debut}-${m.titre}`}
              className="moment"
              data-etat={m.fin <= minute ? "passe" : m.debut <= minute ? "encours" : "avenir"}
              data-rdv={m.rdv || undefined}
              style={{ left: pct(m.debut - debut), width: `calc(${pct(m.fin - m.debut)} - 2px)`, top: m.rang ? "50%" : 0, height: deuxRangs ? "calc(50% - 1px)" : "100%" }}
            >
              <span className="sr-only">
                De {heure(m.debut)} à {heure(m.fin)} : {m.titre}
              </span>
              <span aria-hidden className="block truncate text-sm font-semibold">
                {uv ?? texte}
              </span>
              {uv && !deuxRangs && (
                <span aria-hidden className="block truncate text-[13px]">
                  {texte}
                </span>
              )}
            </li>
          );
        })}
      </ol>
      <div aria-hidden className="relative h-5 text-xs tabular-nums">
        {heures.map((h, i) => (
          <span key={h} className={`texte-doux absolute top-1 whitespace-nowrap ${i % 3 ? "max-md:hidden" : ""}`} style={{ left: pct(h * 60 - debut), transform: `translateX(${i === 0 ? "0" : i === heures.length - 1 ? "-100%" : "-50%"})` }}>
            {h} h
          </span>
        ))}
      </div>
      <span aria-hidden className="aiguille" style={{ left: pct(minute - debut) }} />
    </section>
  );
}

/**
 * `depart` : données et instant lus par le serveur (accueil), affichés tout de suite. Sans lui
 * (bande), `d` vaut null jusqu'à la première lecture.
 */
export function useJournee(depart?: { donnees: Donnees; instant: Instant }) {
  const [d, setD] = useState<Donnees | null>(depart?.donnees ?? null);
  const [{ jour, minute }, setInstant] = useState<Instant>(() => depart?.instant ?? instantDe(new Date()));
  const [coupure, setCoupure] = useState<string | null>(null);
  const [message, setMessage] = useState<Message | null>(null);
  const [cochees, setCochees] = useState<number[]>([]);
  const [occupe, setOccupe] = useState(false);
  const minuteurLu = useRef(Boolean(depart?.donnees.minuteur));

  /** Relit tout. Ce qui ne répond pas garde sa dernière valeur : la bande ne se vide jamais. */
  const charger = useCallback(async () => {
    const jour = isoJour(new Date());
    const demain = new Date();
    demain.setDate(demain.getDate() + 1);
    const chemins: Partial<Record<keyof Donnees, string>> = {
      taches: "taches",
      plan: `plan?date=${jour}`,
      agenda: `agenda/evenements?debut=${jour}&fin=${isoJour(demain)}`,
      objectifs: "objectifs",
      accueil: "accueil",
      semaine: "semaine",
      // Une seule fois : relire le minuteur consommerait les fins de séance que ChronoVue annonce.
      ...(minuteurLu.current ? {} : { minuteur: "minuteur" }),
    };
    const lus = await Promise.all(
      Object.entries(chemins).map(([cle, chemin]) =>
        appel(chemin).then(
          (v) => [cle, v] as const,
          () => null,
        ),
      ),
    );
    const recus = lus.filter((l) => l !== null);
    if (recus.some(([cle]) => cle === "minuteur")) minuteurLu.current = true;
    if (recus.length > 0) setD((avant) => ({ ...avant, ...Object.fromEntries(recus) }));
    const h = new Date().toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
    setCoupure((avant) => (recus.length > 0 ? null : (avant ?? h)));
  }, []);

  useEffect(() => {
    void charger();
    const avancer = () => setInstant(instantDe(new Date()));
    avancer();
    const horloge = setInterval(avancer, 5000);
    const retour = () => document.visibilityState === "visible" && void charger();
    document.addEventListener("visibilitychange", retour);
    window.addEventListener("online", retour);
    return () => {
      clearInterval(horloge);
      document.removeEventListener("visibilitychange", retour);
      window.removeEventListener("online", retour);
    };
  }, [charger]);

  // Accueil : la page serveur a été relue (discussion, fin de séance), ses données remplacent les nôtres.
  const donnees = depart?.donnees;
  useEffect(() => {
    if (donnees) setD((avant) => ({ ...avant, ...donnees }));
  }, [donnees]);

  useEffect(() => {
    const relire = setInterval(() => void charger(), coupure ? REESSAYER_MS : RAFRAICHIR_MS);
    return () => clearInterval(relire);
  }, [charger, coupure]);

  useEffect(() => {
    if (!message) return;
    const effacer = setTimeout(() => setMessage(null), MESSAGE_MS);
    return () => clearTimeout(effacer);
  }, [message]);

  const agir = async (action: () => Promise<unknown>, reussite?: Message | ((r: unknown) => Message)) => {
    setOccupe(true);
    try {
      const r = await action();
      setMessage(typeof reussite === "function" ? reussite(r) : (reussite ?? null));
    } catch (e) {
      setMessage({ texte: e instanceof ErreurApi ? e.message : "Action impossible.", erreur: true });
    }
    await charger();
    setOccupe(false);
  };

  const cocher = async (t: Tache) => {
    if (cochees.includes(t.id)) return;
    setCochees((c) => [...c, t.id]);
    await agir(() => envoyer(`taches/${t.id}`, "PATCH", { fait: true }), {
      texte: `« ${decouper(t.titre).texte} » faite`,
      annuler: () => envoyer(`taches/${t.id}`, "PATCH", { fait: false }),
    });
    setCochees((c) => c.filter((id) => id !== t.id));
  };
  const reporter = (t: Tache) =>
    agir(() => envoyer(`taches/${t.id}`, "PATCH", { date_echeance: jour }), {
      texte: `« ${decouper(t.titre).texte} » reportée à aujourd'hui`,
      annuler: () => envoyer(`taches/${t.id}`, "PATCH", { date_echeance: t.date_echeance }),
    });
  const planifier = () =>
    agir(
      () => envoyer("plan", "POST"),
      (r) => {
        const n = (r as PlanJour).creneaux.length;
        return { texte: n === 0 ? "Aucune session à placer aujourd'hui" : `Journée planifiée : ${n} session${n > 1 ? "s" : ""}` };
      },
    );

  const moments = d ? momentsDuJour(d.plan ?? null, d.agenda ?? null, jour) : [];
  return { d, jour, minute, moments, coupure, message, occupe, cochees, agir, cocher, reporter, planifier };
}
type Journee = ReturnType<typeof useJournee>;

/** Ce qui est prévu à cet instant, puis la suite. */
export function Maintenant({ moments, minute }: Pick<Journee, "moments" | "minute">) {
  const enCours = moments.find((m) => m.debut <= minute && minute < m.fin);
  const suivant = moments.find((m) => m.debut > minute);
  return (
    <section aria-labelledby="ecran-maintenant" className="flex min-h-0 min-w-0 flex-col">
      <h2 id="ecran-maintenant" className="texte-doux text-xs font-bold tracking-widest uppercase">
        Maintenant
      </h2>
      <p className="mt-1 truncate font-mono text-3xl leading-tight font-bold">{enCours ? (decouper(enCours.titre).uv ?? "En cours") : "Libre"}</p>
      {enCours && <p className="mt-1 line-clamp-2 text-lg leading-snug font-semibold">{decouper(enCours.titre).texte}</p>}
      {(enCours || suivant) && (
        <p className="texte-doux mt-1 text-[15px]">
          {enCours ? `Encore ${duree(enCours.fin - minute)}, jusqu'à ${heure(enCours.fin)}` : `Pendant ${duree(suivant!.debut - minute)}, jusqu'à ${heure(suivant!.debut)}`}
        </p>
      )}
      <p className="texte-doux mt-auto line-clamp-3 text-[15px] leading-snug">
        {suivant ? (
          <>
            Ensuite, à {heure(suivant.debut)} : <span className="text-[var(--texte)]">{suivant.titre}</span>
          </>
        ) : moments.length === 0 ? (
          "Aucune session ni rendez-vous aujourd'hui."
        ) : (
          "Ta journée est finie."
        )}
      </p>
    </section>
  );
}

/** Tâches du jour ou en retard, à cocher. `lien` (« Tout voir ») : avec un titre de section, pour l'accueil. */
export function AFaire({ journee: { d, jour, cochees, occupe, cocher, reporter }, lien }: { journee: Journee; lien?: ReactNode }) {
  const [vueTaches, setVueTaches] = useState("jour");
  const taches = trierTaches(d?.taches?.taches ?? [], jour);
  const enRetard = vueTaches === "retard";
  const liste = enRetard ? taches.retard : taches.jour;
  const choix = (
    <Choix
      nom="Tâches affichées"
      valeur={vueTaches}
      changer={setVueTaches}
      options={[
        ["jour", <>Aujourd&apos;hui {taches.jour.length}</>],
        ["retard", <>En retard {taches.retard.length}</>],
      ]}
    />
  );
  return (
    <section aria-label={lien ? "Tâches" : "À faire"} className="flex min-h-0 min-w-0 flex-col">
      {lien ? (
        <TitreSection titre="Tâches">
          {choix}
          {lien}
        </TitreSection>
      ) : (
        choix
      )}
      {liste.length === 0 ? (
        <p className="texte-doux my-auto text-base">{enRetard ? "Aucun retard." : "Rien à faire pour aujourd'hui."}</p>
      ) : (
        <ul key={vueTaches} className="ecran-liste -mx-2">
          {liste.map((t) => {
            const { uv, texte, temps } = decouper(t.titre);
            return (
              <li key={t.id} className="flex items-center" data-faite={cochees.includes(t.id) || undefined}>
                <button type="button" className="ecran-tache" onClick={() => cocher(t)} aria-label={`Cocher : ${t.titre}`}>
                  <Rond />
                  <Matiere uv={uv} />
                  <span className="line-clamp-2 min-w-0 flex-1">{texte}</span>
                  {temps && !enRetard && <span className="texte-doux flex-none text-sm">{temps}</span>}
                </button>
                {enRetard && (
                  <button type="button" className="min-h-11 flex-none px-2 text-sm font-semibold text-[var(--accent)]" disabled={occupe} onClick={() => reporter(t)} aria-label={`Reporter à aujourd'hui : ${t.titre}`}>
                    Reporter
                  </button>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

/** Échéances à venir, ou la semaine : mode, priorités à cocher et objectifs mesurés. `titre` : la vue
 * affichée donne son nom à la section, et un bouton passe à l'autre (accueil). */
export function Suivi({ journee: { d, agir }, titre = false }: { journee: Journee; titre?: boolean }) {
  const [vueSuivi, setVueSuivi] = useState("echeances");
  const mesures = (d?.objectifs?.objectifs ?? []).filter((o) => o.statut === "actif" && o.mesure);
  const echeances = aVenir(d?.accueil?.devoirs ?? []);
  const sem = d?.semaine;
  const priorites = (sem?.priorites ?? []).map((p, i) => ({ ...p, i })).filter((p) => p.texte);
  return (
    <section aria-label="Suivi" className="flex min-h-0 min-w-0 flex-col">
      {titre ? (
        <TitreSection titre={vueSuivi === "echeances" ? "Échéances" : "Ma semaine"}>
          <button type="button" className="lien-section" onClick={() => setVueSuivi(vueSuivi === "echeances" ? "semaine" : "echeances")}>
            {vueSuivi === "echeances" ? "Voir la semaine" : "Voir les échéances"}
          </button>
        </TitreSection>
      ) : (
        <Choix
          nom="Suivi affiché"
          valeur={vueSuivi}
          changer={setVueSuivi}
          options={[
            ["echeances", "Échéances"],
            ["semaine", "Semaine"],
          ]}
        />
      )}
      {vueSuivi === "echeances" ? (
        echeances.length === 0 ? (
          <p className="texte-doux my-auto text-base">Aucune échéance à venir.</p>
        ) : (
          <ul className="ecran-liste flex flex-col gap-2 pt-1">
            {echeances.map((e) => (
              <li key={e.id} className="flex-none leading-snug">
                <span className="flex items-baseline justify-between gap-2">
                  <span className="truncate font-semibold">{e.uv ?? e.texte}</span>
                  <span className={`flex-none text-sm tabular-nums ${e.jours <= 2 ? "font-semibold text-[var(--alerte)]" : ""}`}>{e.jours === 1 ? "demain" : `dans ${e.jours} jours`}</span>
                </span>
                {e.uv && <span className="texte-doux block truncate text-sm">{e.texte}</span>}
              </li>
            ))}
          </ul>
        )
      ) : (
        <div className="ecran-liste flex flex-col gap-2 pt-1">
          {sem && <p className="texte-doux flex-none text-sm">Mode {sem.modes.find((x) => x.code === sem.mode)?.libelle.toLowerCase()}</p>}
          {priorites.length > 0 && (
            <ul aria-label="Priorités de la semaine" className="-mx-2 flex-none">
              {priorites.map((p) => (
                <li key={p.i} data-faite={p.fait || undefined}>
                  <button
                    type="button"
                    className="ecran-tache"
                    aria-pressed={p.fait}
                    onClick={() => agir(() => envoyer(`semaine/${sem!.semaine}`, "PUT", { faits: sem!.priorites.map((q, j) => (j === p.i ? !q.fait : q.fait)) }))}
                  >
                    <Rond />
                    <span className="line-clamp-2 min-w-0 flex-1">{p.texte}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
          {mesures.map((o) => (
            <div key={o.id} className="flex-none">
              <span className="block truncate text-sm">{o.mesure!.libelle}</span>
              <span className="text-lg font-semibold tabular-nums">{valeurMesure(o.mesure!.valeur, o.mesure!.unite)}</span>{" "}
              <span className="texte-doux text-sm">sur {valeurMesure(o.mesure!.cible, o.mesure!.unite)}</span>
              <span role="img" aria-label={`${Math.round(o.mesure!.avancement * 100)} %`} className="ecran-jauge" data-ok={o.etat === "ok" || undefined}>
                <span style={{ transform: `scaleX(${Math.min(1, o.mesure!.avancement)})` }} />
              </span>
            </div>
          ))}
          {mesures.length === 0 && priorites.length === 0 && <p className="texte-doux text-base">Aucun objectif mesuré pour l&apos;instant.</p>}
        </div>
      )}
    </section>
  );
}

/** Résultat de la dernière action, avec « Annuler », ou coupure du serveur. */
export function Statut({ journee: { d, message, coupure, agir } }: { journee: Journee }) {
  return (
    <>
      <p role="status" className={`truncate px-2 empty:p-0 text-sm ${message?.erreur || (coupure && !message) ? "text-[var(--alerte)]" : ""}`}>
        {message ? message.texte : coupure && d ? `Jarvis ne répond plus depuis ${coupure} : dernières données lues` : ""}
      </p>
      {message?.annuler && (
        <button type="button" className="!text-[var(--accent)]" onClick={() => agir(message.annuler!, { texte: "Annulé" })}>
          Annuler
        </button>
      )}
    </>
  );
}

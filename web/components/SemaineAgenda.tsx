"use client";

import { ChevronLeft, ChevronRight, WandSparkles } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { touche } from "@/lib/agenda";
import { appel, envoyer, ErreurApi } from "@/lib/client";
import { decaler } from "@/lib/dates";
import type { AgendaEvenements, Creneau, Evenement, PlanJour, Tache } from "@/lib/types";

const DEBUT_H = 6;
const FIN_H = 22;
const HEURE_PX = 44; // hauteur d'une heure dans la grille
const COULEUR_GENRE = { examen: "var(--alerte)", devoir: "#3f78b8" } as const;

const aujourdhui = () => new Intl.DateTimeFormat("en-CA").format(new Date());
const lundiDe = (iso: string) => decaler(iso, -((new Date(`${iso}T00:00:00Z`).getUTCDay() + 6) % 7));
const fmt = (iso: string, o: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat("fr-FR", { ...o, timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`));
const minutes = (hhmm: string) => Number(hhmm.slice(0, 2)) * 60 + Number(hhmm.slice(3, 5));
const hhmm = (m: number) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;

type Bloc = { cle: string; debut: number; fin: number; titre: string; detail: string; genre: "rdv" | "plan"; fait?: boolean; voie?: number; voies?: number };

/** Place les blocs qui se chevauchent côte à côte (voies), groupe par groupe. */
function ranger(blocs: Bloc[]): Bloc[] {
  const tries = [...blocs].sort((a, b) => a.debut - b.debut || b.fin - a.fin);
  const sortie: Bloc[] = [];
  let groupe: Bloc[] = [];
  let finGroupe = -1;
  const fermer = () => {
    const voies: number[] = []; // fin de la dernière occupation de chaque voie
    for (const b of groupe) {
      let v = voies.findIndex((f) => f <= b.debut);
      if (v === -1) v = voies.push(0) - 1;
      voies[v] = b.fin;
      b.voie = v;
    }
    for (const b of groupe) b.voies = voies.length;
    sortie.push(...groupe);
    groupe = [];
  };
  for (const b of tries) {
    if (groupe.length && b.debut >= finGroupe) fermer();
    groupe.push({ ...b });
    finGroupe = Math.max(finGroupe, b.fin);
  }
  fermer();
  return sortie;
}

/** Rendez-vous horaires d'un jour, coupés à ce jour (un rendez-vous de nuit déborde sur deux jours). */
function blocsRdv(evenements: Evenement[], jour: string): Bloc[] {
  return evenements
    .filter((e) => !e.journee && touche(e, jour))
    .map((e) => {
      const debut = e.debut.slice(0, 10) === jour ? minutes(e.debut.slice(11, 16)) : 0;
      const fin = e.fin.slice(0, 10) === jour ? minutes(e.fin.slice(11, 16)) : 24 * 60;
      return { cle: `r${e.uid}-${e.debut}`, debut, fin: Math.max(fin, debut + 15), titre: e.titre, detail: e.lieu ?? "", genre: "rdv" as const };
    });
}

/**
 * Semaine de l'agenda, du lundi au dimanche, de 6 h à 22 h : rendez-vous (agenda Radicale) et
 * sessions placées par le planificateur dans la grille horaire ; rendez-vous d'un jour entier et
 * tâches à échéance en haut de chaque jour. `version` change quand les tâches changent ailleurs.
 */
export default function SemaineAgenda({ version = 0 }: { version?: number }) {
  const jour = aujourdhui();
  const [lundi, setLundi] = useState(() => lundiDe(jour));
  const jours = useMemo(() => Array.from({ length: 7 }, (_, i) => decaler(lundi, i)), [lundi]);
  const [agenda, setAgenda] = useState<AgendaEvenements | null>(null);
  const [plans, setPlans] = useState<Record<string, Creneau[]>>({});
  const [taches, setTaches] = useState<Tache[]>([]);
  const [occupe, setOccupe] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [maintenant, setMaintenant] = useState<number | null>(null);

  const chargerPlans = async () => {
    const r = await Promise.all(jours.map((d) => appel<PlanJour>(`plan?date=${d}`).catch(() => null)));
    setPlans(Object.fromEntries(jours.map((d, i) => [d, r[i]?.creneaux ?? []])));
  };

  useEffect(() => {
    let perime = false;
    appel<AgendaEvenements>(`agenda/evenements?debut=${jours[0]}&fin=${jours[6]}`)
      .then((r) => !perime && setAgenda(r))
      .catch(() => !perime && setAgenda(null));
    void chargerPlans();
    return () => {
      perime = true;
    };
  }, [jours]);

  useEffect(() => {
    appel<{ taches: Tache[] }>("taches")
      .then((r) => setTaches(r.taches))
      .catch(() => setTaches([]));
    void chargerPlans(); // une tâche cochée barre aussi sa session
  }, [version]);

  // Trait de l'heure actuelle, mis à jour chaque minute (rendu côté client seulement).
  useEffect(() => {
    const maj = () => {
      const d = new Date();
      setMaintenant(d.getHours() * 60 + d.getMinutes());
    };
    maj();
    const t = setInterval(maj, 60_000);
    return () => clearInterval(t);
  }, []);

  async function planifier() {
    setOccupe(true);
    setMessage(null);
    try {
      const p = await envoyer<PlanJour>("plan", "POST");
      setPlans((x) => ({ ...x, [p.date]: p.creneaux }));
      if (p.erreur) setMessage("Agenda injoignable : plan fait sans les rendez-vous du Calendrier.");
      else if (p.creneaux.length === 0) setMessage("Rien à placer : pas de tâche ouverte ou pas de créneau libre.");
    } catch (e) {
      setMessage(e instanceof ErreurApi ? e.message : "Erreur inattendue.");
    } finally {
      setOccupe(false);
    }
  }

  // Les sessions du plan sont aussi envoyées dans l'agenda : on les montre une seule fois (depuis le plan).
  const evenements = (agenda?.evenements ?? []).filter((e) => !e.uid.startsWith("jarvis-plan-"));
  const ouvertes = taches.filter((t) => t.statut === "todo" || t.statut === "en_cours");
  const heures = Array.from({ length: FIN_H - DEBUT_H }, (_, i) => DEBUT_H + i);
  const hauteur = (FIN_H - DEBUT_H) * HEURE_PX;
  const y = (m: number) => ((Math.min(Math.max(m, DEBUT_H * 60), FIN_H * 60) - DEBUT_H * 60) / 60) * HEURE_PX;
  const semaineCourante = jours.includes(jour);

  return (
    <div className="flex flex-col gap-3" role="region" aria-label="Semaine">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <button type="button" className="bouton compact !px-2 pointer-coarse:min-w-11" aria-label="Semaine précédente" onClick={() => setLundi(decaler(lundi, -7))}>
            <ChevronLeft aria-hidden size={18} />
          </button>
          <h2 className="font-extrabold" aria-live="polite">
            Semaine du {fmt(jours[0], { day: "numeric", month: jours[0].slice(5, 7) === jours[6].slice(5, 7) ? undefined : "short" })} au {fmt(jours[6], { day: "numeric", month: "long" })}
          </h2>
          <button type="button" className="bouton compact !px-2 pointer-coarse:min-w-11" aria-label="Semaine suivante" onClick={() => setLundi(decaler(lundi, 7))}>
            <ChevronRight aria-hidden size={18} />
          </button>
          {!semaineCourante && (
            <button type="button" className="bouton pilule compact !px-3 text-xs" onClick={() => setLundi(lundiDe(jour))}>
              Cette semaine
            </button>
          )}
        </div>
        <button type="button" className="bouton pilule compact !px-3 flex items-center gap-1 text-xs pointer-coarse:!min-h-11" onClick={planifier} disabled={occupe} aria-busy={occupe}>
          <WandSparkles aria-hidden size={14} />
          {occupe ? "Je place tes tâches…" : plans[jour]?.length ? "Refaire le plan du jour" : "Planifier ma journée"}
        </button>
      </div>
      {message && (
        <p role="status" className="texte-doux text-sm">
          {message}
        </p>
      )}
      {agenda?.erreur && (
        <p className="text-sm" style={{ color: "var(--attention)" }}>
          Agenda injoignable : les rendez-vous ne s&apos;affichent pas.
        </p>
      )}
      <p className="texte-doux flex flex-wrap gap-x-4 gap-y-1 text-xs" aria-hidden>
        {(
          [
            ["Rendez-vous", "var(--ok)"],
            ["Session planifiée", "var(--accent)"],
            ["Examen", COULEUR_GENRE.examen],
            ["Devoir", COULEUR_GENRE.devoir],
          ] as const
        ).map(([l, c]) => (
          <span key={l} className="flex items-center gap-1.5">
            <span className="size-2.5 rounded-sm" style={{ background: c }} />
            {l}
          </span>
        ))}
      </p>

      <div className="-mx-1 overflow-x-auto px-1" tabIndex={0} role="region" aria-label="Semaine heure par heure">
        <div className="grid min-w-[42rem] grid-cols-[2.75rem_repeat(7,minmax(0,1fr))]">
          {/* En-têtes des jours */}
          <span />
          {jours.map((d) => (
            <p key={d} className={`flex flex-col items-center pb-1 text-xs font-semibold ${d === jour ? "text-[var(--accent)]" : "texte-doux"}`}>
              <span className="first-letter:uppercase">{fmt(d, { weekday: "short" })}</span>
              <span className={`grid size-7 place-items-center rounded-full text-sm font-extrabold tabular-nums ${d === jour ? "bg-[var(--accent)] text-[var(--sur-accent)]" : "text-[var(--texte)]"}`}>{Number(d.slice(8))}</span>
            </p>
          ))}

          {/* Journée entière : rendez-vous sur tout le jour et tâches à échéance */}
          <span className="texte-doux self-start pt-1 pr-1 text-right text-[10px] leading-3">Tâches</span>
          {jours.map((d) => {
            const lignes = [
              ...evenements.filter((e) => e.journee && touche(e, d)).map((e) => ({ cle: `j${e.uid}`, texte: e.titre, couleur: "var(--ok)" })),
              ...ouvertes
                .filter((t) => t.date_echeance?.slice(0, 10) === d)
                .map((t) => ({ cle: `t${t.id}`, texte: t.cours && t.genre ? `${t.cours} · ${t.titre}` : t.titre, couleur: t.genre ? COULEUR_GENRE[t.genre] : d < jour ? "var(--alerte)" : "var(--texte-doux)" })),
            ];
            const max = 3;
            return (
              <ul key={d} aria-label={`Échéances du ${fmt(d, { weekday: "long", day: "numeric", month: "long" })}`} className="flex min-h-8 min-w-0 flex-col gap-0.5 border-b border-l border-[var(--bord-verre)] p-0.5">
                {lignes.slice(0, lignes.length > max ? max - 1 : max).map((l) => (
                  <li key={l.cle} title={l.texte} className="truncate rounded bg-[var(--verre)] px-1 text-[11px] leading-4 font-semibold" style={{ borderLeft: `3px solid ${l.couleur}` }}>
                    {l.texte}
                  </li>
                ))}
                {lignes.length > max && <li className="texte-doux px-1 text-[11px] font-semibold">+{lignes.length - max + 1} autres</li>}
              </ul>
            );
          })}

          {/* Grille horaire */}
          <div className="relative" style={{ height: hauteur }} aria-hidden>
            {heures.map((h) => (
              <span key={h} className="texte-doux absolute right-1 -translate-y-1/2 text-[10px] tabular-nums" style={{ top: (h - DEBUT_H) * HEURE_PX }}>
                {h} h
              </span>
            ))}
          </div>
          {jours.map((d) => {
            const blocs = ranger([
              ...blocsRdv(evenements, d),
              ...(plans[d] ?? []).map((c) => ({ cle: `p${c.id}`, debut: minutes(c.debut), fin: minutes(c.fin), titre: c.titre, detail: "", genre: "plan" as const, fait: c.statut_tache === "fait" })),
            ]).filter((b) => b.fin > DEBUT_H * 60 && b.debut < FIN_H * 60);
            return (
              <ul
                key={d}
                aria-label={`Horaires du ${fmt(d, { weekday: "long", day: "numeric", month: "long" })}`}
                className={`relative border-l border-[var(--bord-verre)] ${d === jour ? "bg-[color-mix(in_srgb,var(--accent)_5%,transparent)]" : ""}`}
                style={{ height: hauteur, backgroundImage: `repeating-linear-gradient(to bottom, var(--bord-verre) 0 1px, transparent 1px ${HEURE_PX}px)` }}
              >
                {blocs.map((b) => {
                  const haut = y(b.debut);
                  const h = Math.max(y(b.fin) - haut, 18);
                  const couleur = b.genre === "rdv" ? "var(--ok)" : "var(--accent)";
                  return (
                    <li
                      key={b.cle}
                      title={`${hhmm(b.debut)}–${hhmm(b.fin)} ${b.titre}${b.detail ? ` · ${b.detail}` : ""}`}
                      className={`absolute overflow-hidden rounded-md px-1 py-0.5 text-[11px] leading-tight ${b.fait ? "opacity-50" : ""}`}
                      style={{
                        top: haut + 1,
                        height: h - 2,
                        left: `calc(${(100 * b.voie!) / b.voies!}% + 2px)`,
                        width: `calc(${100 / b.voies!}% - 4px)`,
                        background: `color-mix(in srgb, ${couleur} ${b.genre === "rdv" ? 22 : 16}%, var(--fond-2))`,
                        borderLeft: `3px ${b.genre === "plan" ? "dashed" : "solid"} ${couleur}`,
                      }}
                    >
                      {h < 36 ? (
                        // Bloc court : heure et titre sur une seule ligne
                        <span className={`block truncate font-semibold ${b.fait ? "line-through" : ""}`}>
                          <span className="font-bold tabular-nums">{hhmm(b.debut)}</span> {b.titre}
                        </span>
                      ) : (
                        <>
                          <span className="block font-bold tabular-nums">{hhmm(b.debut)}</span>
                          <span className={`block font-semibold ${b.fait ? "line-through" : ""}`}>{b.titre}</span>
                        </>
                      )}
                    </li>
                  );
                })}
                {d === jour && maintenant !== null && maintenant >= DEBUT_H * 60 && maintenant <= FIN_H * 60 && (
                  <li aria-hidden className="pointer-events-none absolute right-0 left-0 z-10 h-0.5 bg-[var(--alerte)]" style={{ top: y(maintenant) }}>
                    <span className="absolute -top-1 -left-1 size-2.5 rounded-full bg-[var(--alerte)]" />
                  </li>
                )}
              </ul>
            );
          })}
        </div>
      </div>
    </div>
  );
}

"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import Courbe from "@/components/Courbe";
import { appel, envoyer, ErreurApi } from "@/lib/client";
import type { CourbeConcentration, EtatConcentration } from "@/lib/types";

const duree = (m: number) => (m >= 60 ? `${Math.floor(m / 60)} h ${String(Math.round(m % 60)).padStart(2, "0")}` : `${Math.round(m)} min`);
const jourLong = (iso: string) =>
  new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`));

/**
 * Page Concentration, à côté du chrono : sessions du jour choisi (champ date ou clic sur la courbe)
 * et saisie de temps fait sans le chrono ; en dessous, la courbe des 30 derniers jours.
 * La courbe vient du serveur (props) : après un ajout, `router.refresh()` la relit.
 */
export default function HistoriqueConcentration({
  courbe,
  initial,
  domaines,
}: {
  courbe: CourbeConcentration;
  initial: EtatConcentration;
  domaines: Record<string, string>;
}) {
  const aujourdhui = courbe.points.at(-1)?.date ?? initial.date;
  const [jour, setJour] = useState(initial.date);
  const [etat, setEtat] = useState<EtatConcentration>(initial);
  const [minutes, setMinutes] = useState("");
  const [domaine, setDomaine] = useState("ecole");
  const [erreur, setErreur] = useState<string | null>(null);
  const [envoi, setEnvoi] = useState(false);
  const router = useRouter();

  // Page relue (chrono arrêté, séance du minuteur close) : l'état d'aujourd'hui arrive en props.
  useEffect(() => {
    if (jour === initial.date) setEtat(initial);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initial]);

  // Sessions du jour choisi : relues à chaque changement de jour.
  useEffect(() => {
    if (jour === etat.date) return;
    let annule = false;
    appel<EtatConcentration>(`concentration?date=${jour}`)
      .then((r) => !annule && setEtat(r))
      .catch(() => !annule && setErreur("Impossible de lire ce jour."));
    return () => {
      annule = true;
    };
  }, [jour, etat.date]);

  async function valider(e: React.FormEvent) {
    e.preventDefault();
    const n = Number(minutes);
    if (!Number.isInteger(n) || n < 1 || n > 720) return setErreur("Durée entre 1 et 720 minutes.");
    setEnvoi(true);
    try {
      setEtat(await envoyer<EtatConcentration>("concentration/ajouter", "POST", { minutes: n, domaine, date: jour }));
      setMinutes("");
      setErreur(null);
      router.refresh();
    } catch (err) {
      setErreur(err instanceof ErreurApi ? err.message : "Erreur inattendue.");
    } finally {
      setEnvoi(false);
    }
  }

  const choisir = (d: string) => {
    setErreur(null);
    setJour(d);
  };

  const courbeJour = (
    <section aria-label="Historique de concentration" className="verre bloc grid grid-cols-1 items-center gap-5 p-5 md:grid-cols-2 lg:col-span-2">
      <Courbe
        titre="Concentration par jour"
        periode="30 jours"
        points={courbe.points.map((p) => ({ date: p.date, valeur: p.minutes }))}
        format={duree}
        onChoisir={choisir}
        choisie={jour}
      />
      <div className="flex flex-col gap-4">
      <dl className="grid grid-cols-3 gap-2 text-center text-sm md:text-base">
        <div>
          <dt className="texte-doux text-xs">Moyenne / jour</dt>
          <dd className="valeur font-extrabold tabular-nums">{duree(courbe.moyenne_min)}</dd>
        </div>
        <div>
          <dt className="texte-doux text-xs">Total 30 j</dt>
          <dd className="valeur font-extrabold tabular-nums">{duree(courbe.total_min)}</dd>
        </div>
        <div>
          <dt className="texte-doux text-xs">Jours travaillés</dt>
          <dd className="valeur font-extrabold tabular-nums">{courbe.jours_actifs} / 30</dd>
        </div>
      </dl>
      <p className="texte-doux text-xs">Touche un jour de la courbe pour voir ses sessions ou y ajouter du temps.</p>
      </div>
    </section>
  );

  return (
    <>
      <section aria-label="Jour choisi" className="verre bloc flex flex-col gap-5 p-5">
        <div className="flex flex-col gap-2">
          <div className="flex items-baseline justify-between gap-2">
            <h2 className="text-xs font-bold tracking-widest uppercase texte-doux">{jour === aujourdhui ? "Aujourd'hui" : jourLong(jour)}</h2>
            <p className="text-sm">
              Total{" "}
              <span className="valeur font-extrabold tabular-nums" data-testid="total-concentration">
                {duree(etat.total_min)}
              </span>
            </p>
          </div>
          {etat.date !== jour ? (
            <p className="texte-doux text-sm">Chargement…</p>
          ) : etat.sessions.length === 0 ? (
            <p className="texte-doux text-sm">Aucune session ce jour-là.</p>
          ) : (
            <ul className="flex flex-col gap-2" aria-label="Sessions de ce jour">
              {etat.sessions.map((s) => (
                <li key={s.id} className="flex items-center justify-between gap-3 rounded-xl bg-[var(--verre)] px-3 py-2 text-sm">
                  <span className="min-w-0">
                    <span className="font-semibold tabular-nums">
                      {s.heure_debut} → {s.heure_fin ?? "en cours"}
                    </span>
                    <span className="texte-doux block truncate text-xs">{domaines[s.domaine ?? ""] ?? "Sans domaine"}</span>
                  </span>
                  <span className="shrink-0 font-bold tabular-nums">{s.duree_min != null ? duree(s.duree_min) : "…"}</span>
                </li>
              ))}
            </ul>
          )}
        </div>

        <form onSubmit={valider} className="mt-auto flex flex-col gap-3" aria-label="Noter du temps de concentration">
          <h2 className="text-xs font-bold tracking-widest uppercase texte-doux">Noter du temps sans le chrono</h2>
          <div className="grid grid-cols-2 gap-3">
            <label className="flex flex-col gap-1 text-sm font-semibold">
              Jour
              <input type="date" className="champ" max={aujourdhui} value={jour} onChange={(e) => e.target.value && choisir(e.target.value)} />
            </label>
            <label className="flex flex-col gap-1 text-sm font-semibold">
              Minutes
              <input
                className="champ tabular-nums"
                inputMode="numeric"
                placeholder="45"
                value={minutes}
                onChange={(e) => setMinutes(e.target.value.replace(/\D/g, "").slice(0, 3))}
              />
            </label>
          </div>
          <label className="flex flex-col gap-1 text-sm font-semibold">
            Domaine
            <select className="champ" value={domaine} onChange={(e) => setDomaine(e.target.value)}>
              {Object.entries(domaines).map(([cle, libelle]) => (
                <option key={cle} value={cle}>
                  {libelle}
                </option>
              ))}
            </select>
          </label>
          <button type="submit" className="bouton bouton-principal" disabled={envoi || !minutes}>
            {jour === aujourdhui ? "Ajouter à aujourd'hui" : `Ajouter au ${jourLong(jour)}`}
          </button>
          {erreur && (
            <p role="alert" className="text-sm" style={{ color: "var(--alerte)" }}>
              {erreur}
            </p>
          )}
          <p className="texte-doux text-xs">Chrono, minuteur (séances de travail seulement) et ajouts s&apos;additionnent au temps de concentration du journal.</p>
        </form>
      </section>
      {courbeJour}
    </>
  );
}

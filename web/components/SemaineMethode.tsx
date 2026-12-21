"use client";

import { useEffect, useState } from "react";

import { CaseRonde } from "@/components/TachesJour";
import { appel, envoyer, ErreurApi } from "@/lib/client";
import type { CompteurSemaine, EtatSemaine, ModeSemaine, Priorite } from "@/lib/types";

/**
 * Méthode de la semaine, en tête de la page Revue du dimanche : mode P.A.C.E., compteurs depuis
 * lundi face aux cibles du mode, et les 3 priorités (cochables, modifiables). Le mode se choisit à
 * la revue ; on peut le baisser ici en cours de semaine.
 */

export const texteValeur = (c: CompteurSemaine) => {
  if (c.valeur === null) return "—";
  if (c.unite === "min") return `${Math.floor(c.valeur / 60)} h ${String(Math.round(c.valeur % 60)).padStart(2, "0")}`;
  return String(Math.round(c.valeur));
};

export function Compteurs({ compteurs }: { compteurs: CompteurSemaine[] }) {
  return (
    <ul className="flex flex-col gap-2" aria-label="Compteurs de la semaine">
      {compteurs.map((c) => {
        const part = c.cible && c.valeur !== null ? Math.min(c.valeur / c.cible, 1) : 0;
        return (
          <li key={c.code} className="flex flex-col gap-1">
            <span className="flex items-baseline justify-between gap-3 text-sm">
              <span className="font-semibold">{c.libelle}</span>
              <span className="tabular-nums">
                <span className={c.atteint ? "font-bold text-[var(--ok)]" : "font-bold"}>{texteValeur(c)}</span>
                <span className="texte-doux"> / {c.cible_texte}</span>
              </span>
            </span>
            {c.cible !== null && (
              <span className="h-1.5 overflow-hidden rounded-full bg-[var(--fond-2)]" aria-hidden>
                <span className="block h-full rounded-full" style={{ width: `${part * 100}%`, background: c.atteint ? "var(--ok)" : "var(--accent)" }} />
              </span>
            )}
          </li>
        );
      })}
    </ul>
  );
}

export function Priorites({ semaine, priorites, apres }: { semaine: string; priorites: Priorite[]; apres: (e: EtatSemaine) => void }) {
  const [textes, setTextes] = useState(priorites.map((p) => p.texte));
  // Recopie le serveur seulement si ses textes changent : une autre réponse (mode, case cochée)
  // ne doit pas effacer une priorité en cours de saisie.
  const serveur = JSON.stringify(priorites.map((p) => p.texte));
  useEffect(() => setTextes(JSON.parse(serveur)), [serveur]);
  const enregistrer = async (corps: object) => apres(await envoyer<EtatSemaine>(`semaine/${semaine}`, "PUT", corps));
  return (
    <ol className="flex flex-col gap-2" aria-label="Les 3 priorités de la semaine">
      {priorites.map((p, i) => (
        <li key={i} className="flex items-center gap-1">
          {/* Étiquette de 44 px autour de la case : cible tactile confortable. */}
          <label htmlFor={`priorite-${semaine}-${i}`} className="grid size-11 shrink-0 place-items-center">
            <CaseRonde
              id={`priorite-${semaine}-${i}`}
              coche={p.fait}
              libelle={`Priorité ${i + 1} faite`}
              changer={(fait) => void enregistrer({ faits: priorites.map((q, j) => (j === i ? fait : q.fait)) })}
            />
          </label>
          <input
            className={`champ min-w-0 flex-1 ${p.fait ? "line-through texte-doux" : ""}`}
            aria-label={`Priorité ${i + 1}`}
            placeholder={`Priorité ${i + 1}`}
            maxLength={200}
            value={textes[i] ?? ""}
            onChange={(e) => setTextes(textes.map((t, j) => (j === i ? e.target.value : t)))}
            onBlur={() => textes[i] !== p.texte && void enregistrer({ priorites: textes })}
          />
        </li>
      ))}
    </ol>
  );
}

export function ChoixMode({ mode, modes, changer }: { mode: ModeSemaine; modes: EtatSemaine["modes"]; changer: (m: ModeSemaine) => void }) {
  return (
    <div role="radiogroup" aria-label="Mode de la semaine" className="flex flex-wrap gap-2">
      {modes.map((m) => (
        <button
          key={m.code}
          type="button"
          role="radio"
          aria-checked={m.code === mode}
          title={m.quand}
          onClick={() => changer(m.code)}
          className={`bouton ${m.code === mode ? "bouton-principal" : ""}`}
        >
          {m.libelle}
        </button>
      ))}
    </div>
  );
}

export default function SemaineMethode() {
  const [e, setE] = useState<EtatSemaine | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  useEffect(() => {
    appel<EtatSemaine>("semaine").then(setE, () => setErreur("Semaine indisponible."));
  }, []);
  if (!e) return erreur ? <p className="texte-doux">{erreur}</p> : null;
  const changerMode = async (mode: ModeSemaine) => {
    try {
      setE(await envoyer<EtatSemaine>(`semaine/${e.semaine}`, "PUT", { mode }));
    } catch (x) {
      setErreur(x instanceof ErreurApi ? x.message : "Mode non enregistré.");
    }
  };
  const mode = e.modes.find((m) => m.code === e.mode);
  return (
    <section className="verre bloc flex flex-col gap-4 p-4 sm:p-5" aria-labelledby="titre-semaine-methode">
      <h2 id="titre-semaine-methode" className="text-lg font-extrabold">
        Cette semaine · <span className="text-[var(--accent)]">{mode?.libelle}</span>
        <span className="texte-doux ml-2 text-sm font-normal">{mode?.quand}</span>
      </h2>
      <ChoixMode mode={e.mode} modes={e.modes} changer={(m) => void changerMode(m)} />
      <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
        <Compteurs compteurs={e.compteurs} />
        <Priorites semaine={e.semaine} priorites={e.priorites} apres={setE} />
      </div>
      {erreur && <p role="status" className="text-sm text-[var(--alerte)]">{erreur}</p>}
    </section>
  );
}

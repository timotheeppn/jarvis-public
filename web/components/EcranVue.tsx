"use client";

import { Moon } from "lucide-react";
import { useEffect, useState } from "react";

import ChronoVue from "@/components/ChronoVue";
import { AFaire, Maintenant, Statut, Suivi, useJournee } from "@/components/Journee";
import Ruban from "@/components/Ruban";
import { basculerNuitEcran } from "@/lib/theme";

/**
 * Bande du ScreenPad, sous l'écran principal (1536 × 412 avec le zoom de 125 % de GNOME, 1920 × 515
 * sans zoom), ouverte par l'appli scripts/screenpad.py : ce qu'on fait maintenant, l'outil de
 * concentration de Jarvis (ChronoVue, chrono et Pomodoro), les tâches à cocher, les échéances ou la
 * semaine, puis la journée en ruban sur toute la largeur. La bande ne défile pas ; seules les listes
 * trop longues défilent au doigt. Couleurs : lavande, en clair, ou en sombre par la touche lune.
 * Les raccourcis sont de vrais liens `target=_blank` : l'appli les ouvre dans le navigateur du PC,
 * sur l'écran principal.
 */

const LIENS = [
  { page: "/note", nom: "Note du jour" },
  { page: "/", nom: "Parler à Jarvis" },
  { page: "/objectifs", nom: "Objectifs" },
  { page: "/ecole", nom: "École" },
];

export default function EcranVue() {
  const journee = useJournee();
  const { d, moments, minute, coupure, occupe, planifier } = journee;
  const [nuit, setNuit] = useState(false);
  useEffect(() => setNuit(document.documentElement.dataset.mode === "sombre"), []);

  return (
    <div className="ecran fixed inset-0 z-40 flex flex-col gap-2 overflow-auto bg-[var(--fond-1)] px-5 pt-3 pb-1.5">
      <h1 className="sr-only">Jarvis, écran du jour</h1>
      {!d ? (
        <p className="texte-doux m-auto text-lg" role="status">
          {coupure ? "Jarvis ne répond pas. La bande s'affichera dès qu'il revient." : "Lecture de ta journée…"}
        </p>
      ) : (
        <>
          <div className="grid min-h-0 flex-1 grid-cols-1 gap-9 md:grid-cols-[minmax(0,0.95fr)_auto_minmax(0,1.35fr)_minmax(0,0.95fr)]">
            <Maintenant moments={moments} minute={minute} />

            {d.minuteur && d.objectifs ? (
              <ChronoVue disposition="bande" initial={d.minuteur} domaines={d.objectifs.domaines} objectifs={d.objectifs.objectifs.filter((o) => o.statut === "actif")} />
            ) : (
              <p className="texte-doux w-[36rem] self-center">Le minuteur ne répond pas encore.</p>
            )}

            <AFaire journee={journee} />

            <Suivi journee={journee} />
          </div>

          <Ruban moments={moments} minute={minute} />
        </>
      )}

      <div className="flex min-h-11 flex-none flex-wrap items-center justify-between gap-x-6">
        <nav aria-label="Raccourcis" className="ecran-raccourcis -ml-3 flex flex-wrap items-center">
          {LIENS.map((l) => (
            <a key={l.page} href={l.page} target="_blank" rel="noopener">
              {l.nom}
            </a>
          ))}
          {d?.semaine?.revue.due && (
            <a href="/revue" target="_blank" rel="noopener">
              Faire la revue
            </a>
          )}
          <button type="button" disabled={occupe} onClick={planifier}>
            Planifier ma journée
          </button>
        </nav>
        <div className="ecran-raccourcis flex min-w-0 items-center gap-1">
          <Statut journee={journee} />
          <button type="button" className="touche-lune" aria-pressed={nuit} aria-label="Mode sombre" onClick={() => setNuit(basculerNuitEcran())}>
            <Moon aria-hidden size={20} fill={nuit ? "currentColor" : "none"} />
          </button>
        </div>
      </div>
    </div>
  );
}

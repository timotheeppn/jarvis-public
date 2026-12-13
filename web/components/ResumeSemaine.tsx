"use client";

import { ChevronLeft, ChevronRight, Sparkles } from "lucide-react";
import { Fragment, useEffect, useState, type ReactNode } from "react";

import { appel, envoyer, ErreurApi } from "@/lib/client";
import { decaler } from "@/lib/dates";
import type { ResumeHebdo } from "@/lib/types";

const jourMois = (iso: string) => new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "long", timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`));

/** **gras** dans une ligne. */
function enLigne(texte: string): ReactNode {
  return texte.split(/(\*\*[^*]+\*\*)/g).map((m, i) => (m.startsWith("**") && m.endsWith("**") ? <strong key={i}>{m.slice(2, -2)}</strong> : <Fragment key={i}>{m}</Fragment>));
}

/** Markdown du résumé (titres `##`, puces, paragraphes) : juste ce que Claude écrit, sans dépendance. */
function Markdown({ texte }: { texte: string }) {
  const blocs: ReactNode[] = [];
  let puces: string[] = [];
  const vider = () => {
    if (puces.length) blocs.push(<ul key={`u${blocs.length}`} className="ml-5 list-disc space-y-1">{puces.map((p, i) => <li key={i}>{enLigne(p)}</li>)}</ul>);
    puces = [];
  };
  for (const ligne of texte.split("\n")) {
    const l = ligne.trim();
    if (/^[-*] /.test(l)) puces.push(l.slice(2));
    else {
      vider();
      if (/^#{1,4} /.test(l)) blocs.push(<h3 key={`h${blocs.length}`} className="mt-3 text-base font-extrabold">{l.replace(/^#+ /, "")}</h3>);
      else if (l) blocs.push(<p key={`p${blocs.length}`}>{enLigne(l)}</p>);
    }
  }
  vider();
  return <div className="flex flex-col gap-1.5 text-sm leading-relaxed">{blocs}</div>;
}

/**
 * Résumé de la semaine écrit par Claude (dimanche soir, ou à la demande) : ce qui a été fait,
 * décidé, appris, le corps, ce qui a glissé et trois priorités. Navigation de semaine en semaine.
 */
export default function ResumeSemaine() {
  const [jour, setJour] = useState<string | null>(null); // null : cette semaine
  const [etat, setEtat] = useState<ResumeHebdo | null>(null);
  const [occupe, setOccupe] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const chemin = jour ? `cerveau/resume?semaine=${jour}` : "cerveau/resume";

  useEffect(() => {
    setMessage(null);
    appel<ResumeHebdo>(chemin)
      .then(setEtat)
      .catch((e) => setMessage(e instanceof ErreurApi ? e.message : "Erreur inattendue."));
  }, [chemin]);

  async function ecrire() {
    setOccupe(true);
    setMessage(null);
    try {
      setEtat(await envoyer<ResumeHebdo>(chemin, "POST"));
    } catch (e) {
      setMessage(e instanceof ErreurApi ? e.message : "Erreur inattendue.");
    } finally {
      setOccupe(false);
    }
  }

  return (
    <section className="verre bloc flex flex-col gap-3 p-4 sm:p-5" aria-labelledby="titre-resume">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="titre-resume" className="flex items-center gap-2 text-lg font-extrabold">
          <Sparkles aria-hidden size={18} /> Résumé de la semaine
        </h2>
        {etat && (
          <nav className="flex min-w-0 items-center gap-1" aria-label="Choisir la semaine">
            <button type="button" className="bouton compact shrink-0 !px-2 pointer-coarse:size-11" aria-label="Semaine précédente" onClick={() => setJour(decaler(etat.lundi, -7))}>
              <ChevronLeft aria-hidden size={16} />
            </button>
            <span className="min-w-0 text-center text-sm font-bold tabular-nums">
              {etat.etiquette.replace("-S", " · semaine ")} <span className="texte-doux font-normal">({jourMois(etat.lundi)} – {jourMois(etat.dimanche)})</span>
            </span>
            <button type="button" className="bouton compact shrink-0 !px-2 pointer-coarse:size-11" aria-label="Semaine suivante" onClick={() => setJour(decaler(etat.lundi, 7))}>
              <ChevronRight aria-hidden size={16} />
            </button>
          </nav>
        )}
      </div>
      {etat?.resume ? (
        <Markdown texte={etat.resume.texte} />
      ) : (
        etat && <p className="texte-doux text-sm">Pas encore de résumé pour cette semaine. Claude l&apos;écrit tout seul le dimanche à 20 h, ou maintenant avec le bouton.</p>
      )}
      {message && (
        <p role="status" className="text-sm" style={{ color: "var(--attention)" }}>
          {message}
        </p>
      )}
      {etat && (
        <div className="flex flex-wrap items-center gap-2">
          <button type="button" className="bouton pilule compact !px-3 flex w-fit items-center gap-1 text-xs pointer-coarse:!min-h-11" onClick={ecrire} disabled={occupe || !etat.ia} aria-busy={occupe}>
            <Sparkles aria-hidden size={14} />
            {occupe ? "Claude écrit le résumé… (jusqu'à 1 min)" : etat.resume ? "Réécrire le résumé" : "Écrire le résumé"}
          </button>
          {!etat.ia && <span className="texte-doux text-xs">Claude est coupé (JARVIS_IA=0).</span>}
          {etat.resume && <span className="texte-doux text-xs">Écrit le {etat.resume.cree_le.slice(0, 16).replace(" ", " à ")} · copié dans Obsidian</span>}
        </div>
      )}
    </section>
  );
}

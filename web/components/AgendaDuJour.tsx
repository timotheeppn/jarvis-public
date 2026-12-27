"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

import CarteOnglet, { Lignes, type Taille } from "@/components/CarteOnglet";
import Ruban from "@/components/Ruban";
import { TELEPHONE } from "@/lib/accueil";
import { appel } from "@/lib/client";
import { decouper, duree, heure, instantDe, isoJour, type Instant, type Moment, momentsDuJour } from "@/lib/ecran";
import type { AgendaEvenements, PlanJour } from "@/lib/types";

const RELIRE_MS = 5 * 60_000;
type Journee = { moments: Moment[] | null; minute: number };
const Contexte = createContext<Journee>({ moments: null, minute: 0 });

/**
 * Plan et rendez-vous du jour pour la carte Agenda, lus par le navigateur après l'affichage (l'agenda
 * prend ~0,7 s) et une seule fois pour toutes les cartes de la page. `seulementTelephone` : la carte
 * n'est visible que là, on ne lit donc rien sur grand écran.
 */
export function AgendaDuJour({ instant, seulementTelephone = false, children }: { instant: Instant; seulementTelephone?: boolean; children: ReactNode }) {
  const [moments, setMoments] = useState<Moment[] | null>(null);
  const [minute, setMinute] = useState(instant.minute);
  // `instant` change quand la page serveur est relue (discussion) : l'agenda est relu aussi.
  useEffect(() => {
    const mq = matchMedia(TELEPHONE);
    const lire = async () => {
      if (document.hidden || (seulementTelephone && !mq.matches)) return;
      const jour = isoJour(new Date());
      const demain = new Date();
      demain.setDate(demain.getDate() + 1);
      const [plan, agenda] = await Promise.all([
        appel<PlanJour>(`plan?date=${jour}`).catch(() => null),
        appel<AgendaEvenements>(`agenda/evenements?debut=${jour}&fin=${isoJour(demain)}`).catch(() => null),
      ]);
      if (plan || agenda) setMoments(momentsDuJour(plan, agenda, jour));
    };
    const avancer = () => setMinute(instantDe(new Date()).minute);
    void lire();
    avancer();
    const horloge = setInterval(avancer, 15_000);
    const relire = setInterval(() => void lire(), RELIRE_MS);
    const retour = () => void lire();
    document.addEventListener("visibilitychange", retour);
    mq.addEventListener("change", retour);
    return () => {
      clearInterval(horloge);
      clearInterval(relire);
      document.removeEventListener("visibilitychange", retour);
      mq.removeEventListener("change", retour);
    };
  }, [instant, seulementTelephone]);
  return <Contexte.Provider value={{ moments, minute }}>{children}</Contexte.Provider>;
}

/** Le moment en cours, sinon le suivant : heure et phrase. */
export function resumeAgenda(moments: Moment[], minute: number) {
  const enCours = moments.find((m) => m.debut <= minute && minute < m.fin);
  const suivant = moments.find((m) => m.debut > minute);
  const m = enCours ?? suivant;
  return {
    valeur: m ? heure(m.debut) : "Libre",
    detail: enCours
      ? `${decouper(enCours.titre).texte}, encore ${duree(enCours.fin - minute)}`
      : suivant
        ? `${decouper(suivant.titre).texte}, dans ${duree(suivant.debut - minute)}`
        : moments.length
          ? "ta journée est finie"
          : "rien de prévu aujourd'hui",
    suite: moments.filter((x) => x.debut > minute && x !== m),
  };
}

/** Carte Agenda des accueils en cartes. `ruban` : la journée à l'échelle, quand il y a la place. */
export function CarteAgenda({ taille, part, ruban = false, lignes = 3 }: { taille: Taille; part?: number; ruban?: boolean; lignes?: number }) {
  const { moments, minute } = useContext(Contexte);
  if (!moments) return <CarteOnglet slug="agenda" taille={taille} part={part} />;
  const { valeur, detail, suite } = resumeAgenda(moments, minute);
  return (
    <CarteOnglet
      slug="agenda"
      taille={taille}
      part={part}
      valeur={valeur}
      detail={detail}
      corps={
        <div className="flex flex-col gap-3">
          {ruban && <Ruban moments={moments} minute={minute} />}
          {suite.length > 0 && <Lignes nom="Suite de la journée" lignes={suite.slice(0, lignes).map((m) => ({ cle: `${m.debut}-${m.titre}`, texte: m.titre, fin: heure(m.debut) }))} />}
        </div>
      }
    />
  );
}

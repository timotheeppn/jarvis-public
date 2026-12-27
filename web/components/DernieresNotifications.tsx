"use client";

import { Pause, Play } from "lucide-react";
import { useEffect, useState } from "react";

import { appel } from "@/lib/client";

type Notification = { id: number; source: string; titre: string; texte: string | null; cree_le: string };

const CLE_PAUSE = "jarvis:bande-pause";
const VITESSE = 40; // pixels par seconde
const FRAICHEUR_MS = 60_000;
const DEUX_JOURS_MS = 2 * 86_400_000;
// Alertes techniques : elles ont leur place dans la liste de l'iPhone, pas ici.
const TECHNIQUES = ["github", "healthchecks"];

// Gardées d'une page à l'autre : la bande s'affiche pleine tout de suite, sans relire à chaque page.
let gardees: { quand: number; liste: Notification[] } = { quand: 0, liste: [] };

const enLigne = (n: Notification) => {
  const texte = [n.titre, n.texte].filter(Boolean).join(" · ").replace(/\s+/g, " ");
  return texte.length > 140 ? `${texte.slice(0, 139)}…` : texte;
};

/**
 * Les 3 dernières notifications non lues des deux derniers jours, qui défilent dans la bande « Menu ». Une
 * seule animation CSS (`transform`), en boucle sans couture grâce à une copie du texte ; un bouton
 * l'arrête, et le choix est gardé. Rien à dire : rien ne s'affiche.
 */
export default function DernieresNotifications() {
  const [liste, setListe] = useState(gardees.liste);
  const [pause, setPause] = useState(false);
  useEffect(() => {
    setPause(localStorage.getItem(CLE_PAUSE) === "1");
    if (Date.now() - gardees.quand < FRAICHEUR_MS) return;
    appel<{ notifications: Notification[] }>("notifications?non_lues=true&limite=50")
      .then((r) => {
        const recentes = r.notifications.filter((n) => !TECHNIQUES.includes(n.source) && Date.now() - Date.parse(n.cree_le.replace(" ", "T")) < DEUX_JOURS_MS);
        gardees = { quand: Date.now(), liste: recentes.slice(0, 3) };
        setListe(gardees.liste);
      })
      .catch(() => {}); // la bande reste un simple bouton
  }, []);
  if (liste.length === 0) return null;

  const basculer = () => {
    localStorage.setItem(CLE_PAUSE, pause ? "0" : "1");
    setPause(!pause);
  };
  const lignes = liste.map((n) => <li key={n.id}>{enLigne(n)}</li>);
  // Vitesse constante, quelle que soit la longueur du texte.
  const regler = (el: HTMLDivElement | null) => el?.style.setProperty("--duree", `${el.firstElementChild!.clientWidth / VITESSE}s`);
  return (
    <div className="notifs" data-pause={pause || undefined}>
      <div ref={regler} className="defile">
        <ul aria-label="Dernières notifications">{lignes}</ul>
        <ul aria-hidden>{lignes}</ul>
      </div>
      <button type="button" onClick={basculer} aria-label={pause ? "Faire défiler les notifications" : "Figer les notifications"}>
        {pause ? <Play aria-hidden size={14} /> : <Pause aria-hidden size={14} />}
      </button>
    </div>
  );
}

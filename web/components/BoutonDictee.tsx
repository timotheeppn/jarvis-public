"use client";

import { LoaderCircle, Mic, Square } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { appareil } from "@/lib/appareil";
import type { EtatNote } from "@/lib/cerveau";
import { appel, ErreurApi } from "@/lib/client";

type Etat = "inactif" | "ecoute" | "transcription";

const DUREE_MAX_MS = 2 * 60 * 1000; // au-delà, l'enregistrement s'arrête seul

// Safari (iPhone, iPad) n'enregistre qu'en mp4 ; Chrome, Brave et Firefox en webm.
const formatAudio = () =>
  ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg"].find((t) => MediaRecorder.isTypeSupported(t)) ?? "";

/**
 * Bouton micro : un appui lance l'enregistrement, un second l'arrête ; l'audio part au PC, où
 * Whisper le transcrit (src/services/dictee.py), et le texte est remis par `onTexte`.
 *
 * Avec `note`, le PC ajoute lui-même le texte à la note de ce jour : la dictée est enregistrée
 * même si l'app est fermée ou le téléphone mis en veille pendant le calcul ; `note.onEtat`
 * reçoit l'état du jour renvoyé par l'API (au lieu de `onTexte`).
 *
 * Caché si la dictée est coupée côté serveur ou si le navigateur ne sait pas enregistrer (le
 * micro exige HTTPS, sauf sur localhost).
 */
export type EtatDicte = EtatNote & { dictee: string; tri?: string };

export default function BoutonDictee({
  onTexte,
  onErreur,
  note,
}: {
  onTexte?: (texte: string) => void;
  onErreur?: (message: string) => void;
  note?: { date: string; onEtat: (etat: EtatDicte) => void };
}) {
  const [disponible, setDisponible] = useState(false);
  const [etat, setEtat] = useState<Etat>("inactif");
  const enregistreur = useRef<MediaRecorder | null>(null);
  const minuterie = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    if (typeof MediaRecorder === "undefined" || !navigator.mediaDevices?.getUserMedia) return;
    appel<{ disponible: boolean }>("dictee")
      .then((r) => setDisponible(r.disponible))
      .catch(() => setDisponible(false));
  }, []);

  // Quitter la page en pleine écoute : micro relâché.
  useEffect(() => () => arreterFlux(), []);

  function arreterFlux() {
    if (minuterie.current) clearTimeout(minuterie.current);
    const r = enregistreur.current;
    if (r && r.state !== "inactive") r.stop();
    r?.stream.getTracks().forEach((t) => t.stop());
  }

  async function demarrer() {
    let flux: MediaStream;
    try {
      flux = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      onErreur?.("Micro refusé ou indisponible. Autorise-le dans les réglages du navigateur.");
      return;
    }
    const type = formatAudio();
    const r = new MediaRecorder(flux, type ? { mimeType: type } : undefined);
    const morceaux: Blob[] = [];
    r.ondataavailable = (e) => e.data.size && morceaux.push(e.data);
    r.onstop = async () => {
      flux.getTracks().forEach((t) => t.stop());
      const audio = new Blob(morceaux, { type: r.mimeType || type || "audio/webm" });
      if (!audio.size) return setEtat("inactif");
      setEtat("transcription");
      try {
        const parametres = note ? `?${new URLSearchParams({ note: note.date, source: appareil() })}` : "";
        const reponse = await appel<{ texte?: string } | EtatDicte>(`dictee${parametres}`, {
          method: "POST",
          body: audio,
          headers: { "Content-Type": audio.type.split(";")[0] },
        });
        if ("dictee" in reponse) note?.onEtat(reponse);
        else if (reponse.texte) onTexte?.(reponse.texte);
        else onErreur?.("Rien entendu. Réessaie en parlant plus près du micro.");
      } catch (e) {
        onErreur?.(e instanceof ErreurApi ? e.message : "Dictée impossible.");
      } finally {
        setEtat("inactif");
      }
    };
    enregistreur.current = r;
    r.start();
    setEtat("ecoute");
    minuterie.current = setTimeout(arreterFlux, DUREE_MAX_MS);
  }

  if (!disponible) return null;
  const ecoute = etat === "ecoute";
  return (
    <button
      type="button"
      className="bouton compact shrink-0 flex items-center justify-center gap-2 pointer-coarse:min-w-11"
      aria-pressed={ecoute}
      aria-label={ecoute ? "Arrêter la dictée" : etat === "transcription" ? "Transcription en cours" : "Dicter"}
      title={ecoute ? "Arrêter et transcrire" : "Dicter (Whisper, sur le PC)"}
      disabled={etat === "transcription"}
      onClick={() => (ecoute ? arreterFlux() : void demarrer())}
      style={ecoute ? { color: "var(--alerte)", borderColor: "var(--alerte)" } : undefined}
    >
      {etat === "transcription" ? (
        <LoaderCircle aria-hidden size={18} className="animate-spin" />
      ) : ecoute ? (
        <Square aria-hidden size={16} fill="currentColor" />
      ) : (
        <Mic aria-hidden size={18} />
      )}
    </button>
  );
}

"use client";

import { DatabaseBackup, Palette, ScrollText } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import MachineVue from "@/components/MachineVue";
import { envoyer, ErreurApi } from "@/lib/client";
import type { EtatSysteme } from "@/lib/types";

// « jarvis-20261201-011500.db » → « 1 déc. 2026, 01:15 »
const dateSauvegarde = (nom: string) => {
  const m = /(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})/.exec(nom);
  if (!m) return nom;
  const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5]));
  return new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "UTC" }).format(d);
};

/** Page Système : état de la base, sauvegarde à la demande et versions (lecture seule). */
export default function SystemeVue({ initial }: { initial: EtatSysteme }) {
  const [e, setE] = useState(initial);
  const [envoi, setEnvoi] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const b = e.base;
  const saine = b.integrite === "ok" && b.version === b.version_attendue;

  async function sauvegarder() {
    setEnvoi(true);
    setErreur(null);
    try {
      const r = await envoyer<EtatSysteme>("systeme/sauvegarde", "POST");
      setE(r);
      setMessage(`Sauvegarde créée et vérifiée : ${r.nouvelle?.nom} (${r.nouvelle?.taille_ko} Ko).`);
    } catch (err) {
      setErreur(err instanceof ErreurApi ? err.message : "Erreur inattendue.");
    } finally {
      setEnvoi(false);
    }
  }

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
      <section className="verre bloc flex flex-col gap-3 p-5" aria-labelledby="titre-base">
        <h2 id="titre-base" className="flex items-center justify-between text-xs font-bold tracking-widest uppercase texte-doux">
          Base de données
          <span className="rounded-full px-2 normal-case tracking-normal" style={{ color: saine ? "var(--ok)" : "var(--alerte)", border: `1px solid ${saine ? "var(--ok)" : "var(--alerte)"}` }}>
            {saine ? "En bonne santé" : "À vérifier"}
          </span>
        </h2>
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
          <dt className="texte-doux">Fichier</dt>
          <dd className="truncate">{b.fichier}</dd>
          <dt className="texte-doux">Taille</dt>
          <dd className="tabular-nums">{b.taille_ko} Ko</dd>
          <dt className="texte-doux">Version</dt>
          <dd className="tabular-nums">
            {b.version}
            {b.version !== b.version_attendue && ` (attendue : ${b.version_attendue}, lance « python main.py init-db »)`}
          </dd>
          <dt className="texte-doux">Intégrité</dt>
          <dd>{b.integrite === "ok" ? "OK (contrôle rapide)" : b.integrite}</dd>
        </dl>
        <ul className="mt-2 grid grid-cols-2 gap-2 text-sm" aria-label="Contenu de la base">
          {e.compteurs.map((c) => (
            <li key={c.table} className="flex justify-between gap-2 rounded-lg bg-[var(--verre)] px-3 py-1.5">
              <span className="truncate">{c.libelle}</span>
              <span className="font-bold tabular-nums">{c.lignes}</span>
            </li>
          ))}
        </ul>
      </section>

      <section className="verre bloc flex flex-col gap-3 p-5" aria-labelledby="titre-sauvegardes">
        <h2 id="titre-sauvegardes" className="text-xs font-bold tracking-widest uppercase texte-doux">
          Sauvegardes
        </h2>
        <p className="texte-doux text-xs break-all">Dossier : {e.sauvegardes.dossier} (les 14 plus récentes sont gardées)</p>
        <button type="button" className="bouton bouton-principal flex items-center justify-center gap-2" disabled={envoi} onClick={sauvegarder}>
          <DatabaseBackup aria-hidden size={18} /> {envoi ? "Sauvegarde…" : "Sauvegarder maintenant"}
        </button>
        <p role="status" className="text-sm text-[var(--accent)]">
          {message}
        </p>
        {erreur && (
          <p role="alert" className="text-sm" style={{ color: "var(--alerte)" }}>
            {erreur}
          </p>
        )}
        {e.sauvegardes.liste.length === 0 ? (
          <p className="texte-doux text-sm">Aucune sauvegarde dans ce dossier.</p>
        ) : (
          <ul className="flex max-h-64 flex-col gap-1 overflow-y-auto pr-1 text-sm" aria-label="Sauvegardes existantes">
            {e.sauvegardes.liste.map((s) => (
              <li key={s.nom} className="flex justify-between gap-2 rounded-lg px-2 py-1 hover:bg-[var(--verre)]">
                <span>{dateSauvegarde(s.nom)}</span>
                <span className="texte-doux tabular-nums">{s.taille_ko} Ko</span>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="verre bloc flex flex-col gap-2 p-5 text-sm" aria-labelledby="titre-versions">
        <h2 id="titre-versions" className="text-xs font-bold tracking-widest uppercase texte-doux">
          Réglages et versions
        </h2>
        <p>
          <Link href="/personnalisation" className="inline-flex min-h-11 items-center gap-2 font-semibold hover:underline">
            <Palette aria-hidden className="h-4 w-4" />
            Accueil, mode clair ou sombre et couleurs : Personnalisation
          </Link>
        </p>
        <p>
          Fuseau horaire : <strong>{e.fuseau}</strong> <span className="texte-doux">(JARVIS_FUSEAU)</span>
        </p>
        <p>
          Python {e.python} · SQLite {e.sqlite}
        </p>
        <p className="texte-doux">Raccourcis : Ctrl+K pour le menu, Ctrl+Z ou Alt+← pour revenir, Espace pour le chrono.</p>
        <Link href="/logs" className="bouton mt-1 flex w-fit items-center gap-2">
          <ScrollText aria-hidden size={16} /> Voir les logs
        </Link>
      </section>

      <MachineVue />

      {/* Règles de Jarvis : le petit système expert qui corrige l'analyse des notes et guide le plan */}
      <section className="verre bloc flex flex-col gap-3 p-5 text-sm lg:col-span-2" aria-labelledby="titre-regles">
        <h2 id="titre-regles" className="text-xs font-bold tracking-widest uppercase texte-doux">
          Règles de Jarvis <span className="valeur font-normal tabular-nums">{e.regles.length}</span>
        </h2>
        <p className="texte-doux">
          Appliquées avant et après Claude quand il trie la note du jour, et par le plan du jour. Elles passent avant l&apos;IA.
        </p>
        <ul className="grid grid-cols-1 gap-x-8 gap-y-3 md:grid-cols-2" aria-label="Règles de Jarvis">
          {e.regles.map((r) => (
            <li key={r.code} className="flex flex-col gap-0.5 border-t border-[var(--bord-verre)] pt-3">
              <span className="font-semibold">{r.nom}</span>
              <span className="texte-doux">
                <span className="valeur text-xs">{r.code}</span> · {r.quand} {r.alors}
              </span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

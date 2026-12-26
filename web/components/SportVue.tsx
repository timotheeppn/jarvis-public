"use client";

import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import Courbe from "@/components/Courbe";
import { envoyer, ErreurApi } from "@/lib/client";
import { lireDuree, lirePesees } from "@/lib/saisieSport";
import type { Resume, TableauSport } from "@/lib/types";

const kg = (v: number) => `${v.toFixed(1).replace(".", ",")} kg`;
const heures = (v: number) => `${Math.floor(v / 60)} h ${String(Math.round(v % 60)).padStart(2, "0")}`;
const isoDecale = (iso: string, jours: number) => {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + jours);
  return d.toISOString().slice(0, 10);
};

const duree = (m: number) => (m >= 60 ? `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")}` : `${m} min`);
const jourCourt = (iso: string) =>
  new Intl.DateTimeFormat("fr-FR", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`));

// Barres horizontales des minutes par catégorie (kiné affiché à part).
function ParCategorie({ resume, categories, kine }: { resume: Resume; categories: string[]; kine: string }) {
  const lignes = categories.filter((c) => c !== kine).map((c) => ({ c, m: resume.par_categorie[c] ?? 0 }));
  const max = Math.max(...lignes.map((l) => l.m), 1);
  return (
    <ul className="flex flex-col gap-2" aria-label="Minutes par catégorie">
      {lignes.map(({ c, m }) => (
        <li key={c} className="grid grid-cols-[minmax(0,9rem)_1fr_auto] items-center gap-3 text-sm">
          <span className="truncate">{c}</span>
          <span className="h-2 overflow-hidden rounded-full bg-[var(--bord-verre)]" aria-hidden>
            <span className="barre block h-full rounded-full bg-[var(--accent)]" style={{ width: `${(100 * m) / max}%` }} />
          </span>
          <span className="w-16 text-right font-bold tabular-nums">{m ? duree(m) : "—"}</span>
        </li>
      ))}
    </ul>
  );
}

function Periode({ titre, resume, categories, kine }: { titre: string; resume: Resume; categories: string[]; kine: string }) {
  return (
    <section className="verre bloc flex flex-col gap-4 p-5" aria-label={titre}>
      <h2 className="text-xs font-bold tracking-widest uppercase texte-doux">{titre}</h2>
      <div className="grid grid-cols-3 gap-3">
        <p className="flex flex-col">
          <span className="valeur text-xl font-extrabold tabular-nums sm:text-2xl">{duree(resume.sport_min)}</span>
          <span className="texte-doux text-xs">de sport</span>
        </p>
        <p className="flex flex-col">
          <span className="valeur text-xl font-extrabold tabular-nums sm:text-2xl">{resume.seances}</span>
          <span className="texte-doux text-xs">séance{resume.seances > 1 ? "s" : ""}</span>
        </p>
        <p className="flex flex-col">
          <span className="text-xl font-extrabold tabular-nums sm:text-2xl">{resume.kine}</span>
          <span className="texte-doux text-xs">kiné (à part)</span>
        </p>
      </div>
      <ParCategorie resume={resume} categories={categories} kine={kine} />
    </section>
  );
}

export default function SportVue({ initial }: { initial: TableauSport }) {
  const [t, setT] = useState(initial);
  const [categorie, setCategorie] = useState(initial.categories[0]);
  const [minutes, setMinutes] = useState("");
  const [notes, setNotes] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [envoi, setEnvoi] = useState(false);
  // Sommeil saisi après coup : la nuit est rangée sur le jour du réveil (veille par défaut).
  const [nuit, setNuit] = useState(isoDecale(initial.date, -1));
  const [dureeNuit, setDureeNuit] = useState("");
  const [etatSommeil, setEtatSommeil] = useState<{ ok: boolean; texte: string } | null>(null);
  // Pesées : une date quelconque (historique compris) ou plusieurs lignes collées.
  const [datePesee, setDatePesee] = useState(initial.date);
  const [poids, setPoids] = useState("");
  const [lot, setLot] = useState("");
  const [etatPoids, setEtatPoids] = useState<{ ok: boolean; texte: string } | null>(null);

  // Courbe du poids : un point par jour, de la première pesée à aujourd'hui, jours vides reliés.
  const courbePoids = (() => {
    if (t.pesees.length === 0) return [];
    const parJour = new Map(t.pesees.map((p) => [p.date, p.poids_kg]));
    const debut = t.pesees[t.pesees.length - 1].date;
    const fin = t.pesees[0].date > t.date ? t.pesees[0].date : t.date;
    const points: { date: string; valeur: number | null }[] = [];
    for (let d = debut; d <= fin; d = isoDecale(d, 1)) points.push({ date: d, valeur: parJour.get(d) ?? null });
    return points;
  })();
  const periodePoids = courbePoids.length
    ? `toute la période, depuis le ${new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(`${courbePoids[0].date}T00:00:00Z`))}`
    : "l'historique";
  const sommeilDe = (d: string) => t.courbe.find((p) => p.date === d)?.sommeil_min ?? null;

  function choisirNuit(d: string) {
    setNuit(d);
    const m = sommeilDe(d);
    setDureeNuit(m != null ? `${Math.floor(m / 60)}h${String(m % 60).padStart(2, "0")}` : "");
    setEtatSommeil(null);
  }

  async function noterSommeil(e: React.FormEvent, effacer = false) {
    e.preventDefault();
    const m = effacer ? null : lireDuree(dureeNuit);
    if (!effacer && (m === null || m < 30 || m > 1200)) {
      setEtatSommeil({ ok: false, texte: "Durée : par exemple 7h30, 7:30 ou 7,5." });
      return;
    }
    try {
      setT(await envoyer<TableauSport>(`sport/sommeil/${nuit}`, "PUT", { sommeil_min: m }));
      setEtatSommeil({ ok: true, texte: effacer ? `Nuit du ${jourCourt(nuit)} effacée.` : `Nuit du ${jourCourt(nuit)} : ${heures(m!)}.` });
    } catch (err) {
      setEtatSommeil({ ok: false, texte: err instanceof ErreurApi ? err.message : "Erreur inattendue." });
    }
  }

  async function noterPoids(e: React.FormEvent) {
    e.preventDefault();
    const n = Number(poids.trim().replace(",", "."));
    if (!poids.trim() || Number.isNaN(n)) {
      setEtatPoids({ ok: false, texte: "Poids : un nombre, par exemple 72,4." });
      return;
    }
    try {
      setT(await envoyer<TableauSport>(`sport/poids/${datePesee}`, "PUT", { poids_kg: n }));
      setPoids("");
      setEtatPoids({ ok: true, texte: `Pesée du ${jourCourt(datePesee)} : ${kg(n)}.` });
    } catch (err) {
      setEtatPoids({ ok: false, texte: err instanceof ErreurApi ? err.message : "Erreur inattendue." });
    }
  }

  async function importerPesees() {
    const { pesees, illisibles } = lirePesees(lot);
    if (pesees.length === 0) {
      setEtatPoids({ ok: false, texte: "Aucune ligne lisible. Format : 12/03/2025 72,4 (une pesée par ligne)." });
      return;
    }
    let dernier: TableauSport | null = null;
    const refusees: string[] = [...illisibles];
    for (const p of pesees) {
      try {
        dernier = await envoyer<TableauSport>(`sport/poids/${p.date}`, "PUT", { poids_kg: p.poids });
      } catch (err) {
        refusees.push(`${p.date} ${p.poids} (${err instanceof ErreurApi ? err.message : "erreur"})`);
      }
    }
    if (dernier) setT(dernier);
    const ok = pesees.length - (refusees.length - illisibles.length);
    setLot(refusees.join("\n"));
    setEtatPoids({
      ok: refusees.length === 0,
      texte: `${ok} pesée${ok > 1 ? "s" : ""} importée${ok > 1 ? "s" : ""}.${refusees.length ? ` ${refusees.length} ligne${refusees.length > 1 ? "s" : ""} non importée${refusees.length > 1 ? "s" : ""}, laissée${refusees.length > 1 ? "s" : ""} dans la zone.` : ""}`,
    });
  }

  async function supprimerPesee(date: string) {
    try {
      setT(await envoyer<TableauSport>(`sport/poids/${date}`, "PUT", { poids_kg: null }));
      setEtatPoids({ ok: true, texte: `Pesée du ${jourCourt(date)} supprimée.` });
    } catch (err) {
      setEtatPoids({ ok: false, texte: err instanceof ErreurApi ? err.message : "Erreur inattendue." });
    }
  }

  async function ajouter(e: React.FormEvent) {
    e.preventDefault();
    const m = minutes.trim() === "" ? null : Number(minutes);
    if (m !== null && (!Number.isInteger(m) || m < 1 || m > 600)) {
      setErreur("Durée : un nombre de minutes entre 1 et 600.");
      return;
    }
    setEnvoi(true);
    setErreur(null);
    try {
      setT(await envoyer<TableauSport>("sport/seances", "POST", { categorie, duree_min: m, notes: notes.trim() || null }));
      setMinutes("");
      setNotes("");
      setMessage(`Séance ajoutée : ${categorie}${m ? `, ${m} min` : ""}.`);
    } catch (err) {
      setErreur(err instanceof ErreurApi ? err.message : "Erreur inattendue.");
    } finally {
      setEnvoi(false);
    }
  }

  async function supprimer(id: number) {
    setErreur(null);
    try {
      setT(await envoyer<TableauSport>(`sport/seances/${id}`, "DELETE"));
      setMessage("Séance supprimée.");
    } catch (err) {
      setErreur(err instanceof ErreurApi ? err.message : "Erreur inattendue.");
    }
  }

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1.618fr)_minmax(0,1fr)]">
      <div className="flex flex-col gap-5">
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
          <Periode titre="7 derniers jours" resume={t.semaine} categories={t.categories} kine={t.kine} />
          <Periode titre="30 derniers jours" resume={t.mois} categories={t.categories} kine={t.kine} />
        </div>
        <section className="verre bloc grid grid-cols-1 gap-5 p-5 md:grid-cols-2" aria-label="Sommeil">
          <div className="flex flex-col gap-1">
            <Courbe titre="Sommeil" couleur="var(--ok)" points={t.courbe.map((p) => ({ date: p.date, valeur: p.sommeil_min }))} format={heures} onChoisir={choisirNuit} choisie={nuit} />
            <p className="texte-doux text-xs">Touche un jour de la courbe pour noter ou corriger sa nuit.</p>
          </div>
          <form onSubmit={(e) => noterSommeil(e)} className="flex flex-col gap-3" aria-label="Noter une nuit passée">
            <h2 className="text-xs font-bold tracking-widest uppercase texte-doux">Noter une nuit après coup</h2>
            <div className="grid grid-cols-2 gap-3">
              <label className="flex flex-col gap-1 text-sm font-semibold">
                Réveil le
                <input type="date" className="champ" max={t.date} value={nuit} onChange={(e) => e.target.value && choisirNuit(e.target.value)} />
              </label>
              <label className="flex flex-col gap-1 text-sm font-semibold">
                Durée
                <input className="champ" placeholder="7h30" value={dureeNuit} onChange={(e) => setDureeNuit(e.target.value)} />
              </label>
            </div>
            <div className="flex flex-wrap gap-2">
              <button type="submit" className="bouton bouton-principal">Enregistrer la nuit</button>
              {sommeilDe(nuit) != null && (
                <button type="button" className="bouton" onClick={(e) => noterSommeil(e, true)}>
                  Effacer
                </button>
              )}
            </div>
            {etatSommeil && (
              <p role={etatSommeil.ok ? "status" : "alert"} className="text-sm" style={{ color: etatSommeil.ok ? "var(--accent)" : "var(--alerte)" }}>
                {etatSommeil.texte}
              </p>
            )}
          </form>
        </section>

        <section className="verre bloc grid grid-cols-1 gap-5 p-5 md:grid-cols-2" aria-label="Poids">
          <div className="flex flex-col gap-4">
            <Courbe titre="Poids" periode={periodePoids} relier points={courbePoids} format={kg} />
            <form onSubmit={noterPoids} className="flex flex-col gap-3" aria-label="Ajouter une pesée">
              <h2 className="text-xs font-bold tracking-widest uppercase texte-doux">Ajouter une pesée</h2>
              <div className="grid grid-cols-[1fr_6rem] gap-3">
                <label className="flex flex-col gap-1 text-sm font-semibold">
                  Date
                  <input type="date" className="champ" max={t.date} value={datePesee} onChange={(e) => setDatePesee(e.target.value)} />
                </label>
                <label className="flex flex-col gap-1 text-sm font-semibold">
                  Poids (kg)
                  <input className="champ" inputMode="decimal" placeholder="72,4" value={poids} onChange={(e) => setPoids(e.target.value)} />
                </label>
              </div>
              <button type="submit" className="bouton bouton-principal flex items-center justify-center gap-2">
                <Plus aria-hidden size={18} /> Ajouter la pesée
              </button>
            </form>
            <details className="text-sm">
              <summary className="cursor-pointer font-semibold">Coller plusieurs pesées</summary>
              <div className="mt-2 flex flex-col gap-2">
                <label className="flex flex-col gap-1">
                  <span className="texte-doux text-xs">Une pesée par ligne : date puis poids (ex. 12/03/2025 72,4 ou 2025-03-12;72.4). Une date déjà notée est remplacée.</span>
                  <textarea className="champ min-h-28 font-mono text-xs" value={lot} onChange={(e) => setLot(e.target.value)} placeholder={"12/03/2025 72,4\n19/03/2025 72,1"} />
                </label>
                <button type="button" className="bouton w-fit" onClick={importerPesees} disabled={!lot.trim()}>
                  Importer
                </button>
              </div>
            </details>
            {etatPoids && (
              <p role={etatPoids.ok ? "status" : "alert"} className="text-sm" style={{ color: etatPoids.ok ? "var(--accent)" : "var(--alerte)" }}>
                {etatPoids.texte}
              </p>
            )}
          </div>
          <div className="flex flex-col gap-2">
            <h2 className="text-xs font-bold tracking-widest uppercase texte-doux">Pesées ({t.pesees.length})</h2>
            {t.pesees.length === 0 ? (
              <p className="texte-doux text-sm">Aucune pesée. Ajoute la première, à la date que tu veux.</p>
            ) : (
              <div className="max-h-[26rem] overflow-y-auto pr-1">
                <table aria-label="Pesées" className="w-full text-sm">
                  <thead className="texte-doux text-left text-xs">
                    <tr>
                      <th className="py-1 font-semibold">Date</th>
                      <th className="py-1 text-right font-semibold">Poids</th>
                      <th className="py-1 text-right font-semibold">Écart</th>
                      <th className="w-8" />
                    </tr>
                  </thead>
                  <tbody>
                    {t.pesees.map((p, i) => {
                      const avant = t.pesees[i + 1];
                      const ecart = avant ? Math.round((p.poids_kg - avant.poids_kg) * 10) / 10 : null;
                      return (
                        <tr key={p.date} className="border-t border-[var(--bord-verre)]">
                          <td className="py-1.5">
                            {new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(`${p.date}T00:00:00Z`))}
                          </td>
                          <td className="py-1.5 text-right font-bold tabular-nums">{kg(p.poids_kg)}</td>
                          <td className="texte-doux py-1.5 text-right tabular-nums">{ecart === null || ecart === 0 ? "—" : `${ecart > 0 ? "+" : "−"}${String(Math.abs(ecart)).replace(".", ",")}`}</td>
                          <td className="py-1.5 text-right">
                            <button type="button" className="texte-doux grid place-items-center rounded-lg p-1 hover:text-[var(--alerte)] pointer-coarse:size-11" aria-label={`Supprimer la pesée du ${p.date}`} onClick={() => supprimerPesee(p.date)}>
                              <Trash2 aria-hidden size={15} />
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </section>
      </div>

      <div className="flex flex-col gap-5">
        <form onSubmit={ajouter} className="verre bloc flex flex-col gap-3 p-5" aria-label="Ajouter une séance">
          <h2 className="text-xs font-bold tracking-widest uppercase texte-doux">Ajouter une séance (aujourd&apos;hui)</h2>
          <label className="flex flex-col gap-1 text-sm font-semibold">
            Catégorie
            <select className="champ" value={categorie} onChange={(e) => setCategorie(e.target.value)}>
              {t.categories.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </label>
          <div className="grid grid-cols-[7rem_1fr] gap-3">
            <label className="flex flex-col gap-1 text-sm font-semibold">
              Durée (min)
              <input className="champ" inputMode="numeric" placeholder="45" value={minutes} onChange={(e) => setMinutes(e.target.value.replace(/\D/g, "").slice(0, 3))} />
            </label>
            <label className="flex flex-col gap-1 text-sm font-semibold">
              Détail (facultatif)
              <input className="champ" placeholder="Fractionné, haut du corps…" maxLength={500} value={notes} onChange={(e) => setNotes(e.target.value)} />
            </label>
          </div>
          <button type="submit" className="bouton bouton-principal flex items-center justify-center gap-2" disabled={envoi}>
            <Plus aria-hidden size={18} /> {envoi ? "Ajout…" : "Ajouter la séance"}
          </button>
          {erreur && (
            <p role="alert" className="text-sm" style={{ color: "var(--alerte)" }}>
              {erreur}
            </p>
          )}
          <p role="status" className="text-sm text-[var(--accent)]">
            {message}
          </p>
        </form>

        <section className="verre bloc flex flex-col gap-3 p-5" aria-labelledby="titre-recentes">
          <h2 id="titre-recentes" className="text-xs font-bold tracking-widest uppercase texte-doux">
            Séances des 30 derniers jours
          </h2>
          {t.seances.length === 0 ? (
            <p className="texte-doux text-sm">Aucune séance. Ajoute la première ci-dessus.</p>
          ) : (
            <ul className="flex max-h-[28rem] flex-col gap-2 overflow-y-auto pr-1" aria-label="Séances récentes">
              {t.seances.map((s) => (
                <li key={s.id} className="flex items-center gap-3 rounded-xl bg-[var(--verre)] px-3 py-2 text-sm">
                  <span className="min-w-0 flex-1">
                    <span className="block font-semibold">
                      {s.categorie}
                      {s.categorie === t.kine && <span className="texte-doux ml-1 text-xs">(à part)</span>}
                    </span>
                    <span className="texte-doux block truncate text-xs">
                      {jourCourt(s.date_entry)}
                      {s.notes ? ` · ${s.notes}` : ""}
                    </span>
                  </span>
                  <span className="shrink-0 font-bold tabular-nums">{s.duree_min ? duree(s.duree_min) : "—"}</span>
                  <button type="button" className="texte-doux grid grid-cols-1 place-items-center rounded-lg p-1 hover:text-[var(--alerte)] pointer-coarse:size-11" aria-label={`Supprimer la séance ${s.categorie} du ${jourCourt(s.date_entry)}`} onClick={() => supprimer(s.id)}>
                    <Trash2 aria-hidden size={16} />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}

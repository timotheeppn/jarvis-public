"use client";

import { ChevronLeft, ChevronRight, Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import BanqueVue from "@/components/BanqueVue";
import { appel, envoyer, ErreurApi } from "@/lib/client";
import { enCentimes, euros, versSaisie } from "@/lib/argent";
import type { CategorieBudget, EtatBanque, TableauBudget } from "@/lib/types";

const nomMois = (mois: string) =>
  new Intl.DateTimeFormat("fr-FR", { month: "long", year: "numeric", timeZone: "UTC" }).format(new Date(`${mois}-01T00:00:00Z`));
const decalerMois = (mois: string, n: number) => {
  const [a, m] = mois.split("-").map(Number);
  const d = new Date(Date.UTC(a, m - 1 + n, 1));
  return `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, "0")}`;
};
const jourCourt = (iso: string) => new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`));
const pourcent = (part: number, total: number) => (total > 0 ? Math.min(100, Math.round((100 * part) / total)) : 0);

function LigneCategorie({ c, agir }: { c: CategorieBudget; agir: (chemin: string, methode: string, corps?: unknown) => Promise<boolean> }) {
  const [plafond, setPlafond] = useState(versSaisie(c.plafond_centimes));
  const [erreur, setErreur] = useState(false);
  const depasse = c.reste_centimes < 0;
  const p = pourcent(c.depense_centimes, c.plafond_centimes);
  async function enregistrer() {
    const centimes = enCentimes(plafond || "0");
    if (centimes === null) return setErreur(true);
    setErreur(false);
    if (centimes !== c.plafond_centimes) await agir(`finances/categories/${c.id}`, "PATCH", { plafond_centimes: centimes });
  }
  return (
    <li className="grid grid-cols-[minmax(0,7rem)_1fr_auto] items-center gap-x-3 gap-y-1 text-sm sm:grid-cols-[minmax(0,8rem)_1fr_7rem_7rem]">
      <span className="truncate font-semibold">{c.nom}</span>
      <span className="h-2 overflow-hidden rounded-full bg-[var(--bord-verre)]" role="img" aria-label={`${c.nom} : ${euros(c.depense_centimes)} dépensés sur ${euros(c.plafond_centimes)}`}>
        <span className="barre block h-full rounded-full" style={{ width: `${c.plafond_centimes ? p : c.depense_centimes ? 100 : 0}%`, background: depasse ? "var(--alerte)" : p >= 80 ? "var(--attention)" : "var(--accent)" }} />
      </span>
      <span className="text-right font-bold tabular-nums" style={depasse ? { color: "var(--alerte)" } : undefined} aria-label={`Reste ${c.nom}`}>
        {c.plafond_centimes || c.depense_centimes ? (depasse ? `${euros(-c.reste_centimes)} de trop` : `reste ${euros(c.reste_centimes)}`) : "—"}
      </span>
      <label className="col-span-3 flex items-center justify-end gap-1 text-xs sm:col-span-1">
        <span className="texte-doux">plafond</span>
        <input
          className="champ compact !w-20 text-right text-sm tabular-nums"
          inputMode="decimal"
          aria-label={`Plafond ${c.nom} (€)`}
          aria-invalid={erreur}
          value={plafond}
          onChange={(e) => setPlafond(e.target.value)}
          onBlur={enregistrer}
          onKeyDown={(e) => e.key === "Enter" && (e.currentTarget as HTMLInputElement).blur()}
        />
      </label>
    </li>
  );
}

export default function FinancesVue({ initial, banque }: { initial: TableauBudget; banque: EtatBanque }) {
  const [t, setT] = useState(initial);
  const [erreur, setErreur] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [depense, setDepense] = useState({ montant: "", categorie_id: String(initial.categories[1]?.id ?? initial.categories[0]?.id ?? ""), libelle: "", date: new Date().toLocaleDateString("sv-SE") });
  const [mois, setMois] = useState({ revenus: versSaisie(initial.revenus_centimes), objectif: versSaisie(initial.objectif_epargne_centimes) });
  const [categorie, setCategorie] = useState({ nom: "", plafond: "" });

  const agir = async (chemin: string, methode: string, corps?: unknown) => {
    setErreur(null);
    try {
      const sep = chemin.includes("?") ? "&" : "?";
      const r = await envoyer<TableauBudget>(methode === "GET" ? chemin : `${chemin}${sep}mois=${t.mois}`, methode, corps);
      setT(r);
      return true;
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : "Erreur inattendue.");
      return false;
    }
  };

  async function changerMois(n: number) {
    setErreur(null);
    try {
      const r = await appel<TableauBudget>(`finances?mois=${decalerMois(t.mois, n)}`);
      setT(r);
      setMois({ revenus: versSaisie(r.revenus_centimes), objectif: versSaisie(r.objectif_epargne_centimes) });
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : "Erreur inattendue.");
    }
  }

  async function ajouterDepense(e: React.FormEvent) {
    e.preventDefault();
    const centimes = enCentimes(depense.montant);
    if (centimes === null || centimes === 0) return setErreur("Montant : un nombre en euros, ex. 12,50.");
    setErreur(null);
    try {
      // La dépense s'affiche dans le mois de sa date.
      setT(await envoyer<TableauBudget>("finances/depenses", "POST", { date: depense.date, montant_centimes: centimes, categorie_id: Number(depense.categorie_id), libelle: depense.libelle.trim() || null }));
      setMessage(`Dépense ajoutée : ${euros(centimes)}.`);
      setDepense({ ...depense, montant: "", libelle: "" });
    } catch (err) {
      setErreur(err instanceof ErreurApi ? err.message : "Erreur inattendue.");
    }
  }

  async function reglerMois(e: React.FormEvent) {
    e.preventDefault();
    const revenus = enCentimes(mois.revenus || "0");
    const objectif = enCentimes(mois.objectif || "0");
    if (revenus === null || objectif === null) return setErreur("Revenus et objectif : des montants en euros, ex. 1 500 ou 1500,00.");
    if (await agir(`finances/mois/${t.mois}`, "PUT", { revenus_centimes: revenus, objectif_epargne_centimes: objectif })) setMessage("Revenus et objectif enregistrés.");
  }

  async function ajouterCategorie(e: React.FormEvent) {
    e.preventDefault();
    const plafond = enCentimes(categorie.plafond || "0");
    if (!categorie.nom.trim()) return setErreur("Donne un nom à la catégorie.");
    if (plafond === null) return setErreur("Plafond : un montant en euros.");
    if (await agir("finances/categories", "POST", { nom: categorie.nom.trim(), plafond_centimes: plafond })) setCategorie({ nom: "", plafond: "" });
  }

  const reste = t.plafond_total_centimes - t.depense_totale_centimes;
  const epargneOk = t.objectif_epargne_centimes > 0 && t.epargne_centimes >= t.objectif_epargne_centimes;

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <button type="button" className="bouton pilule compact !px-2 pointer-coarse:min-w-11" aria-label="Mois précédent" onClick={() => changerMois(-1)}>
            <ChevronLeft aria-hidden size={18} />
          </button>
          <h2 className="min-w-40 text-center text-xl font-extrabold first-letter:uppercase" aria-live="polite">
            {nomMois(t.mois)}
          </h2>
          <button type="button" className="bouton pilule compact !px-2 pointer-coarse:min-w-11" aria-label="Mois suivant" onClick={() => changerMois(1)}>
            <ChevronRight aria-hidden size={18} />
          </button>
        </div>
        {t.jours_restants > 0 && <p className="texte-doux text-sm">{t.jours_restants} jour{t.jours_restants > 1 ? "s" : ""} restant{t.jours_restants > 1 ? "s" : ""} dans le mois</p>}
      </div>
      {erreur && (
        <p role="alert" className="text-sm" style={{ color: "var(--alerte)" }}>
          {erreur}
        </p>
      )}
      <p role="status" className="sr-only">
        {message}
      </p>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <p className="verre bloc flex flex-col p-4">
          <span className="valeur text-2xl font-extrabold tabular-nums" data-testid="depense-totale">
            {euros(t.depense_totale_centimes)}
          </span>
          <span className="texte-doux text-xs">dépensés sur {euros(t.plafond_total_centimes)} de budget</span>
        </p>
        <p className="verre bloc flex flex-col p-4">
          <span className="text-2xl font-extrabold tabular-nums" style={reste < 0 ? { color: "var(--alerte)" } : undefined}>
            {euros(reste)}
          </span>
          <span className="texte-doux text-xs">{reste < 0 ? "au-delà du budget" : "reste à dépenser"}</span>
        </p>
        <p className="verre bloc flex flex-col gap-1 p-4">
          <span className="text-2xl font-extrabold tabular-nums" style={{ color: epargneOk ? "var(--ok)" : t.epargne_centimes < 0 ? "var(--alerte)" : undefined }}>
            {euros(t.epargne_centimes)}
          </span>
          <span className="texte-doux text-xs">épargne du mois (revenus − dépenses){t.objectif_epargne_centimes ? ` · objectif ${euros(t.objectif_epargne_centimes)}` : ""}</span>
          {t.objectif_epargne_centimes > 0 && (
            <span className="h-1.5 overflow-hidden rounded-full bg-[var(--bord-verre)]" role="img" aria-label={`Épargne : ${pourcent(Math.max(t.epargne_centimes, 0), t.objectif_epargne_centimes)} % de l'objectif`}>
              <span className="block h-full rounded-full bg-[var(--ok)]" style={{ width: `${pourcent(Math.max(t.epargne_centimes, 0), t.objectif_epargne_centimes)}%` }} />
            </span>
          )}
        </p>
        <p className="verre bloc flex flex-col p-4">
          <span className="text-2xl font-extrabold tabular-nums">{euros(t.epargne_placee_centimes)}</span>
          <span className="texte-doux text-xs">épargne placée (soldes saisis dans tes comptes)</span>
        </p>
      </div>

      <BanqueVue
        initial={banque}
        categories={t.categories}
        budgetChange={() => {
          appel<TableauBudget>(`finances?mois=${t.mois}`).then(setT, () => {});
        }}
      />

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1.618fr)_minmax(0,1fr)]">
        <section aria-labelledby="titre-categories" className="verre bloc flex flex-col gap-3 p-5">
          <h2 id="titre-categories" className="text-xs font-bold tracking-widest uppercase texte-doux">
            Budget par catégorie
          </h2>
          <ul className="flex flex-col gap-3" aria-label="Catégories">
            {t.categories.map((c) => (
              <LigneCategorie key={`${c.id}-${t.mois}-${c.plafond_centimes}`} c={c} agir={agir} />
            ))}
          </ul>
          <form onSubmit={ajouterCategorie} className="flex flex-wrap gap-2 border-t border-[var(--bord-verre)] pt-3" aria-label="Ajouter une catégorie">
            <input className="champ compact flex-1 text-sm" aria-label="Nom de la nouvelle catégorie" placeholder="Nouvelle catégorie" maxLength={60} value={categorie.nom} onChange={(e) => setCategorie({ ...categorie, nom: e.target.value })} />
            <input className="champ compact !w-28 text-right text-sm" aria-label="Plafond de la nouvelle catégorie (€)" placeholder="Plafond €" inputMode="decimal" value={categorie.plafond} onChange={(e) => setCategorie({ ...categorie, plafond: e.target.value })} />
            <button type="submit" className="bouton compact flex items-center gap-1 text-sm">
              <Plus aria-hidden size={14} /> Ajouter
            </button>
          </form>
        </section>

        <div className="flex flex-col gap-5">
          <form onSubmit={ajouterDepense} className="verre bloc flex flex-col gap-3 p-5" aria-label="Ajouter une dépense">
            <h2 className="text-xs font-bold tracking-widest uppercase texte-doux">Nouvelle dépense</h2>
            <div className="grid grid-cols-[8rem_1fr] gap-3">
              <label className="flex flex-col gap-1 text-sm font-semibold">
                Montant (€)
                <input className="champ text-right tabular-nums" inputMode="decimal" placeholder="12,50" value={depense.montant} onChange={(e) => setDepense({ ...depense, montant: e.target.value })} />
              </label>
              <label className="flex flex-col gap-1 text-sm font-semibold">
                Catégorie
                <select className="champ" value={depense.categorie_id} onChange={(e) => setDepense({ ...depense, categorie_id: e.target.value })}>
                  {t.categories.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.nom}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <div className="grid grid-cols-[1fr_auto] gap-3">
              <label className="flex flex-col gap-1 text-sm font-semibold">
                Libellé (facultatif)
                <input className="champ" maxLength={200} placeholder="Marché, essence…" value={depense.libelle} onChange={(e) => setDepense({ ...depense, libelle: e.target.value })} />
              </label>
              <label className="flex flex-col gap-1 text-sm font-semibold">
                Date
                <input type="date" className="champ !w-auto" value={depense.date} onChange={(e) => setDepense({ ...depense, date: e.target.value })} />
              </label>
            </div>
            <button type="submit" className="bouton bouton-principal flex items-center justify-center gap-2">
              <Plus aria-hidden size={18} /> Ajouter la dépense
            </button>
          </form>

          <form onSubmit={reglerMois} className="verre bloc grid grid-cols-2 gap-3 p-5" aria-label="Revenus et objectif du mois">
            <h2 className="col-span-2 text-xs font-bold tracking-widest uppercase texte-doux">Revenus et épargne du mois</h2>
            <label className="flex flex-col gap-1 text-sm font-semibold">
              Revenus (€)
              <input className="champ text-right tabular-nums" inputMode="decimal" value={mois.revenus} onChange={(e) => setMois({ ...mois, revenus: e.target.value })} />
            </label>
            <label className="flex flex-col gap-1 text-sm font-semibold">
              Objectif d&apos;épargne (€)
              <input className="champ text-right tabular-nums" inputMode="decimal" value={mois.objectif} onChange={(e) => setMois({ ...mois, objectif: e.target.value })} />
            </label>
            <button type="submit" className="bouton col-span-2">
              Enregistrer
            </button>
          </form>

          <section aria-labelledby="titre-depenses" className="verre bloc flex flex-col gap-3 p-5">
            <h2 id="titre-depenses" className="text-xs font-bold tracking-widest uppercase texte-doux">
              Dépenses du mois
            </h2>
            {t.depenses.length === 0 ? (
              <p className="texte-doux text-sm">Aucune dépense ce mois-ci.</p>
            ) : (
              <ul className="flex max-h-96 flex-col gap-1 overflow-y-auto pr-1" aria-label="Dépenses du mois">
                {t.depenses.map((d) => (
                  <li key={d.id} className="flex items-center gap-2 rounded-lg px-2 py-1.5 text-sm hover:bg-[var(--verre)]">
                    <span className="texte-doux w-14 shrink-0 text-xs">{jourCourt(d.date_depense)}</span>
                    <span className="min-w-0 flex-1 truncate">
                      {d.libelle ?? d.categorie}
                      {d.libelle && <span className="texte-doux text-xs"> · {d.categorie}</span>}
                    </span>
                    <span className="shrink-0 font-bold tabular-nums">{euros(d.montant_centimes)}</span>
                    <button type="button" className="texte-doux grid grid-cols-1 place-items-center rounded p-0.5 hover:text-[var(--alerte)] pointer-coarse:size-11" aria-label={`Supprimer la dépense ${d.libelle ?? d.categorie} de ${euros(d.montant_centimes)}`} onClick={() => agir(`finances/depenses/${d.id}`, "DELETE")}>
                      <Trash2 aria-hidden size={14} />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}

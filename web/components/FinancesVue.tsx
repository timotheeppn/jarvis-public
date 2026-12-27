"use client";

import { Archive, ChevronDown, ChevronLeft, ChevronRight, Minus, Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import BanqueVue from "@/components/BanqueVue";
import { enCentimes, euros, versSaisie } from "@/lib/argent";
import { appel, envoyer, ErreurApi } from "@/lib/client";
import type { CategorieBudget, EtatBanque, EtatEpargne, LigneBudget, OperationBanque, PlanEpargne, ProjetEpargne, TableauBudget } from "@/lib/types";

const nomMois = (mois: string) =>
  new Intl.DateTimeFormat("fr-FR", { month: "long", year: "numeric", timeZone: "UTC" }).format(new Date(`${mois.slice(0, 7)}-01T00:00:00Z`));
const decalerMois = (mois: string, n: number) => {
  const [a, m] = mois.split("-").map(Number);
  const d = new Date(Date.UTC(a, m - 1 + n, 1));
  return `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, "0")}`;
};
const jourCourt = (iso: string) => new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(`${iso.slice(0, 10)}T00:00:00Z`));
const pourcent = (part: number, total: number) => (total > 0 ? Math.max(0, Math.min(100, Math.round((100 * part) / total))) : 0);
const titre = "text-xs font-bold tracking-widest uppercase texte-doux";

type Agir = <T>(chemin: string, methode: string, corps?: unknown) => Promise<T | null>;
type AgirBudget = (chemin: string, methode: string, corps?: unknown) => Promise<boolean>;

/** Montant en euros enregistré en quittant le champ (ou Entrée), s'il a changé. */
function ChampMontant({ label, centimes, enregistrer }: { label: string; centimes: number; enregistrer: (centimes: number) => void }) {
  const [valeur, setValeur] = useState(versSaisie(centimes));
  const [erreur, setErreur] = useState(false);
  return (
    <input
      className="champ compact !w-24 shrink-0 text-right tabular-nums"
      inputMode="decimal"
      aria-label={label}
      aria-invalid={erreur}
      placeholder="0"
      value={valeur}
      onChange={(e) => setValeur(e.target.value)}
      onBlur={() => {
        const c = enCentimes(valeur || "0");
        setErreur(c === null);
        if (c !== null && c !== centimes) enregistrer(c);
      }}
      onKeyDown={(e) => e.key === "Enter" && (e.currentTarget as HTMLInputElement).blur()}
    />
  );
}

const COULEUR_NIVEAU = { ok: "var(--ok)", attention: "var(--attention)", alerte: "var(--alerte)", info: undefined } as const;

/** Plan d'épargne : seuil des livrets, ce qu'il faut verser ce mois-ci et les constats du calcul. */
function BlocPlan({ plan, agir }: { plan: PlanEpargne; agir: Agir }) {
  return (
    <section aria-labelledby="titre-plan" className="verre bloc flex flex-col gap-3 p-5" data-testid="plan-epargne">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="titre-plan" className={titre}>
          Plan d&apos;épargne
        </h2>
        <label className="flex flex-wrap items-center gap-2 text-sm font-semibold">
          Ne pas descendre sous
          <ChampMontant key={plan.seuil_centimes} label="Seuil des livrets (€)" centimes={plan.seuil_centimes} enregistrer={(c) => agir("finances/epargne/seuil", "PUT", { seuil_centimes: c })} />
          <span className="texte-doux text-xs font-normal">€ sur les livrets</span>
        </label>
      </div>
      {plan.ce_mois_ci.length > 0 && (
        <div className="flex flex-col gap-1">
          <h3 className="text-sm font-bold">Ce mois-ci, mets de côté</h3>
          <ul className="flex flex-col gap-1 text-sm" aria-label="À mettre de côté ce mois-ci">
            {plan.ce_mois_ci.map((v) => (
              <li key={v.nom} className="flex justify-between gap-2">
                <span>{v.nom}</span>
                <strong className="tabular-nums">{euros(v.centimes)}</strong>
              </li>
            ))}
          </ul>
        </div>
      )}
      <ul className="flex flex-col gap-2 text-sm" aria-label="Constats du plan">
        {plan.messages.map((m) => (
          <li key={m.texte} className={m.niveau === "info" ? "texte-doux" : "font-semibold"} style={{ color: COULEUR_NIVEAU[m.niveau] }}>
            {m.texte}
          </li>
        ))}
      </ul>
      <p className="texte-doux text-xs">Calcul fait par règles, sans IA : les livrets au-dessus du seuil financent d&apos;abord les projets, puis ce qui reste chaque mois, projet après projet.</p>
    </section>
  );
}

/** Ligne d'un revenu ou d'un frais fixe : nom et montant modifiables, supprimable. */
function LigneDetail({ l, agir }: { l: LigneBudget; agir: AgirBudget }) {
  const [nom, setNom] = useState(l.nom);
  return (
    <li className="flex flex-wrap items-center gap-2 text-sm">
      <input
        className="champ compact min-w-24 flex-1 text-sm"
        aria-label={`Nom de la ligne ${l.nom}`}
        maxLength={60}
        value={nom}
        onChange={(e) => setNom(e.target.value)}
        onBlur={() => nom.trim() && nom.trim() !== l.nom && agir(`finances/lignes/${l.id}`, "PATCH", { nom: nom.trim() })}
        onKeyDown={(e) => e.key === "Enter" && (e.currentTarget as HTMLInputElement).blur()}
      />
      <ChampMontant label={`${l.nom} par mois (€)`} centimes={l.montant_centimes} enregistrer={(c) => agir(`finances/lignes/${l.id}`, "PATCH", { montant_centimes: c })} />
      <button type="button" className="texte-doux grid shrink-0 place-items-center rounded p-0.5 hover:text-[var(--alerte)] pointer-coarse:size-11" aria-label={`Supprimer la ligne ${l.nom}`} onClick={() => agir(`finances/lignes/${l.id}`, "DELETE")}>
        <Trash2 aria-hidden size={14} />
      </button>
    </li>
  );
}

/** Ajout d'une ligne (revenu si `categorieId` est absent). */
function AjoutLigne({ categorieId, quoi, exemple, agir }: { categorieId?: number; quoi: string; exemple: string; agir: AgirBudget }) {
  const [nom, setNom] = useState("");
  const [montant, setMontant] = useState("");
  return (
    <form
      className="flex flex-wrap gap-2"
      aria-label={`Ajouter une ligne à ${quoi}`}
      onSubmit={async (e) => {
        e.preventDefault();
        const c = enCentimes(montant || "0");
        if (!nom.trim() || c === null) return;
        if (await agir("finances/lignes", "POST", { categorie_id: categorieId ?? null, nom: nom.trim(), montant_centimes: c })) {
          setNom("");
          setMontant("");
        }
      }}
    >
      <input className="champ compact min-w-24 flex-1 text-sm" aria-label={`Nouvelle ligne de ${quoi}`} placeholder={exemple} maxLength={60} value={nom} onChange={(e) => setNom(e.target.value)} />
      <input className="champ compact !w-24 text-right text-sm" aria-label={`Montant de la nouvelle ligne de ${quoi} (€)`} placeholder="€ / mois" inputMode="decimal" value={montant} onChange={(e) => setMontant(e.target.value)} />
      <button type="submit" className="bouton compact flex items-center gap-1 text-sm" aria-label={`Ajouter à ${quoi}`}>
        <Plus aria-hidden size={14} /> Ajouter
      </button>
    </form>
  );
}

const EXEMPLES: Record<string, string> = { Logement: "Loyer, électricité…", Abonnements: "Canal+, banque…", Transport: "Navigo, essence…", Santé: "Mutuelle…" };

/** Frais fixe : un montant unique, ou le détail de ses lignes (leur somme), à déplier. */
function BlocFrais({ c, agir }: { c: CategorieBudget; agir: AgirBudget }) {
  const [ouvert, setOuvert] = useState(false);
  const detaille = c.lignes.length > 0;
  return (
    <li className="flex flex-col gap-2">
      <div className="flex items-center gap-2 text-sm">
        <button type="button" className="flex min-w-0 flex-1 items-center gap-1 text-left font-semibold pointer-coarse:min-h-11" aria-expanded={ouvert} aria-controls={`frais-${c.id}`} onClick={() => setOuvert(!ouvert)}>
          <ChevronDown aria-hidden size={14} className={`shrink-0 transition-transform ${ouvert ? "" : "-rotate-90"}`} />
          <span className="truncate">{c.nom}</span>
          {detaille && <span className="texte-doux text-xs font-normal">({c.lignes.length})</span>}
        </button>
        {detaille ? (
          <span className="w-24 shrink-0 text-right font-bold tabular-nums">{euros(c.total_centimes)}</span>
        ) : (
          <ChampMontant key={c.plafond_centimes} label={`${c.nom} par mois (€)`} centimes={c.plafond_centimes} enregistrer={(v) => agir(`finances/categories/${c.id}`, "PATCH", { plafond_centimes: v })} />
        )}
        <span className="texte-doux w-8 shrink-0 text-xs">/mois</span>
        <button
          type="button"
          className="texte-doux grid shrink-0 place-items-center rounded p-0.5 hover:text-[var(--alerte)] pointer-coarse:size-11"
          aria-label={`Supprimer le frais fixe ${c.nom}`}
          onClick={() => {
            if (window.confirm(`Supprimer le frais fixe « ${c.nom} » ? Le recréer avec le même nom le fera revenir avec son détail.`)) void agir(`finances/categories/${c.id}`, "PATCH", { actif: false });
          }}
        >
          <Trash2 aria-hidden size={14} />
        </button>
      </div>
      {ouvert && (
        <div id={`frais-${c.id}`} className="ml-4 flex flex-col gap-2 border-l-2 border-[var(--bord-verre)] pl-3">
          {detaille ? (
            <ul className="flex flex-col gap-2" aria-label={`Détail de ${c.nom}`}>
              {c.lignes.map((l) => (
                <LigneDetail key={`${l.id}-${l.nom}-${l.montant_centimes}`} l={l} agir={agir} />
              ))}
            </ul>
          ) : (
            <p className="texte-doux text-xs">Détaille {c.nom.toLowerCase()} en lignes : leur somme remplacera le montant unique.</p>
          )}
          <AjoutLigne categorieId={c.id} quoi={c.nom} exemple={EXEMPLES[c.nom] ?? "Nom de la ligne"} agir={agir} />
        </div>
      )}
    </li>
  );
}

const OPERATIONS_RESUMEES = 8;

/** Opérations du mois, les plus grosses d'abord : filtres dépenses seules et virements entre ses
 * comptes, les 8 premières ou toutes ; chacune peut être écartée (ni dépense ni revenu). */
function BlocOperations({ operations, agir }: { operations: OperationBanque[]; agir: AgirBudget }) {
  const [depenses, setDepenses] = useState(false);
  const [internes, setInternes] = useState(true);
  const [tout, setTout] = useState(false);
  const filtrees = operations.filter((o) => (!depenses || o.montant_centimes < 0) && (internes || !o.interne));
  const visibles = tout ? filtrees : filtrees.slice(0, OPERATIONS_RESUMEES);
  const filtre = (actif: boolean, changer: () => void, texte: string) => (
    <button type="button" className="bouton pilule compact text-xs pointer-coarse:min-h-11" aria-pressed={actif} onClick={changer}>
      {texte}
    </button>
  );
  return (
    <section aria-labelledby="titre-operations" className="verre bloc flex flex-col gap-2 p-5">
      <h2 id="titre-operations" className={titre}>
        Grosses opérations du mois
      </h2>
      <p className="texte-doux text-xs">Les virements entre tes comptes sont repérés seuls. Si une autre opération n&apos;est ni une dépense ni un revenu, écarte-la.</p>
      <div className="flex flex-wrap gap-2" role="group" aria-label="Filtres des opérations">
        {filtre(depenses, () => setDepenses(!depenses), "Dépenses seulement")}
        {filtre(internes, () => setInternes(!internes), "Virements entre mes comptes")}
      </div>
      {visibles.length === 0 ? (
        <p className="texte-doux text-sm">Aucune opération avec ces filtres.</p>
      ) : (
        <ul className="flex flex-col gap-1" aria-label="Grosses opérations du mois">
          {visibles.map((o) => (
            <li key={o.id} className={`flex items-center gap-2 text-sm ${o.ignoree || o.interne ? "texte-doux" : ""} ${o.ignoree && !o.interne ? "line-through" : ""}`}>
              <span className="texte-doux w-14 shrink-0 text-xs">{jourCourt(o.date_operation)}</span>
              <span className="min-w-0 flex-1 truncate" title={o.libelle}>
                {o.libelle}
              </span>
              <span className="shrink-0 font-bold tabular-nums">{euros(o.montant_centimes, true)}</span>
              {o.interne ? (
                <span className="w-[4.5rem] shrink-0 text-center text-xs">entre tes comptes</span>
              ) : (
                <button type="button" className="bouton compact text-xs" aria-pressed={!!o.ignoree} aria-label={`${o.ignoree ? "Compter" : "Écarter"} « ${o.libelle} »`} onClick={() => agir(`finances/banque/transactions/${o.id}/ignorer`, "POST", { ignoree: !o.ignoree })}>
                  {o.ignoree ? "Compter" : "Écarter"}
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {filtrees.length > OPERATIONS_RESUMEES && (
        <button type="button" className="bouton compact self-start text-sm" aria-expanded={tout} onClick={() => setTout(!tout)}>
          {tout ? `Seulement les ${OPERATIONS_RESUMEES} plus grosses` : `Voir les ${filtrees.length} opérations`}
        </button>
      )}
    </section>
  );
}

/** Épargne possible par mois : vide = pas de limite. Enregistrée en quittant le champ. */
function ChampEpargneMax({ centimes, agir }: { centimes: number | null; agir: Agir }) {
  const [valeur, setValeur] = useState(centimes === null ? "" : versSaisie(centimes));
  const [erreur, setErreur] = useState(false);
  return (
    <label className="flex items-center gap-2 text-sm font-semibold">
      <span className="flex-1">Au plus</span>
      <input
        className="champ compact !w-28 text-right tabular-nums"
        inputMode="decimal"
        placeholder="sans limite"
        aria-label="Épargne possible par mois (€)"
        aria-invalid={erreur}
        value={valeur}
        onChange={(ev) => setValeur(ev.target.value)}
        onBlur={() => {
          const c = valeur.trim() ? enCentimes(valeur) : null;
          setErreur(valeur.trim() !== "" && c === null);
          if ((valeur.trim() === "" || c !== null) && c !== centimes) void agir("finances/epargne/max", "PUT", { max_mensuel_centimes: c });
        }}
        onKeyDown={(ev) => ev.key === "Enter" && (ev.currentTarget as HTMLInputElement).blur()}
      />
      <span className="texte-doux text-xs font-normal">€ / mois</span>
    </label>
  );
}

/** Carte d'un projet : avancement, date estimée avec ce qui reste chaque mois, mettre de côté. */
function CarteProjet({ p, capacite, agir }: { p: ProjetEpargne; capacite: number; agir: Agir }) {
  const [montant, setMontant] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);
  const [edition, setEdition] = useState<{ nom: string; cible: string; date: string; description: string } | null>(null);
  const atteint = p.reste_centimes === 0;

  async function enregistrer(ev: React.FormEvent) {
    ev.preventDefault();
    if (!edition) return;
    const cible = enCentimes(edition.cible);
    if (!edition.nom.trim()) return setErreur("Donne un nom au projet.");
    if (!cible) return setErreur("Montant visé : un nombre en euros, ex. 1200.");
    setErreur(null);
    if (await agir(`finances/epargne/projets/${p.id}`, "PATCH", { nom: edition.nom.trim(), cible_centimes: cible, date_cible: edition.date || null, description: edition.description.trim() || null })) setEdition(null);
  }
  const part = pourcent(p.couvert_centimes, p.cible_centimes);

  async function bouger(signe: 1 | -1) {
    const centimes = enCentimes(montant);
    if (!centimes) return setErreur("Un montant en euros, ex. 50.");
    setErreur(null);
    if (await agir(`finances/epargne/projets/${p.id}/mouvements`, "POST", { montant_centimes: signe * centimes })) setMontant("");
  }

  let quand: string;
  if (atteint) quand = "Objectif atteint 🎉";
  else if (p.atteint_le === null) quand = capacite <= 0 ? "Pas de date : tes frais fixes dépassent tes revenus" : "Pas encore de date";
  else if (p.mois_pour_atteindre === 1) quand = "Atteint ce mois-ci";
  else quand = `Atteint en ${nomMois(p.atteint_le)} · dans ${p.mois_pour_atteindre} mois`;

  return (
    <li className="verre bloc flex flex-col gap-3 p-4">
      <div className="flex items-start gap-2">
        <div className="flex min-w-0 flex-1 flex-col">
          <h3 className="truncate font-extrabold">{p.nom}</h3>
          <span className="texte-doux text-xs">
            {euros(p.couvert_centimes)} sur {euros(p.cible_centimes)}
            {p.pris_sur_livrets_centimes > 0 ? ` (dont ${euros(p.pris_sur_livrets_centimes)} de tes livrets)` : ""}
            {p.date_cible ? ` · visé pour ${nomMois(p.date_cible)}` : " · sans date"}
          </span>
        </div>
        <button
          type="button"
          className="bouton compact !px-2 pointer-coarse:min-w-11"
          aria-label={`Modifier le projet ${p.nom}`}
          aria-expanded={edition !== null}
          onClick={() => setEdition(edition ? null : { nom: p.nom, cible: versSaisie(p.cible_centimes), date: p.date_cible ?? "", description: p.description ?? "" })}
        >
          <Pencil aria-hidden size={16} />
        </button>
        <button type="button" className="bouton compact !px-2 pointer-coarse:min-w-11" aria-label={`Archiver le projet ${p.nom}`} title="Archiver (fini ou abandonné)" onClick={() => agir(`finances/epargne/projets/${p.id}`, "PATCH", { archive: true })}>
          <Archive aria-hidden size={16} />
        </button>
        <button
          type="button"
          className="bouton compact !px-2 pointer-coarse:min-w-11"
          aria-label={`Supprimer le projet ${p.nom}`}
          onClick={() => {
            if (window.confirm(`Supprimer « ${p.nom} » et ce qui y a été mis de côté ?`)) void agir(`finances/epargne/projets/${p.id}`, "DELETE");
          }}
        >
          <Trash2 aria-hidden size={16} />
        </button>
      </div>
      {edition && (
        <form className="flex flex-col gap-2 rounded-xl border border-[var(--bord-verre)] p-3" aria-label={`Modifier ${p.nom}`} onSubmit={enregistrer}>
          <label className="flex flex-col gap-1 text-xs font-semibold">
            Nom
            <input className="champ compact" maxLength={60} value={edition.nom} onChange={(ev) => setEdition({ ...edition, nom: ev.target.value })} />
          </label>
          <div className="grid grid-cols-2 gap-2">
            <label className="flex flex-col gap-1 text-xs font-semibold">
              Montant visé (€)
              <input className="champ compact text-right tabular-nums" inputMode="decimal" value={edition.cible} onChange={(ev) => setEdition({ ...edition, cible: ev.target.value })} />
            </label>
            <label className="flex flex-col gap-1 text-xs font-semibold">
              Pour quand
              <input type="date" className="champ compact" value={edition.date} onChange={(ev) => setEdition({ ...edition, date: ev.target.value })} />
            </label>
          </div>
          <label className="flex flex-col gap-1 text-xs font-semibold">
            Descriptif (facultatif)
            <textarea className="champ compact" rows={2} maxLength={500} value={edition.description} onChange={(ev) => setEdition({ ...edition, description: ev.target.value })} />
          </label>
          <div className="flex gap-2">
            <button type="submit" className="bouton bouton-principal compact text-sm">
              Enregistrer
            </button>
            <button type="button" className="bouton compact text-sm" onClick={() => setEdition(null)}>
              Annuler
            </button>
          </div>
        </form>
      )}
      {p.description && !edition && <p className="text-sm break-words whitespace-pre-line">{p.description}</p>}
      <span className="h-2.5 overflow-hidden rounded-full bg-[var(--bord-verre)]" role="img" aria-label={`${p.nom} : ${part} % mis de côté`}>
        <span className="barre block h-full rounded-full" style={{ width: `${part}%`, background: atteint ? "var(--ok)" : "var(--accent)" }} />
      </span>
      <p className="text-sm font-semibold" style={p.en_retard ? { color: "var(--attention)" } : atteint ? { color: "var(--ok)" } : undefined}>
        {quand}
      </p>
      {!atteint && p.date_cible && p.par_mois_centimes !== null && (
        <p className="texte-doux -mt-2 text-xs">
          Pour {nomMois(p.date_cible)} : {euros(p.par_mois_centimes)} par mois{p.en_retard ? ` — il manque ${euros(p.manque_par_mois_centimes)} par mois après les projets d'avant` : ""}.
        </p>
      )}
      {p.placement && <p className="texte-doux -mt-1 text-xs">💡 {p.placement}</p>}
      {!atteint && (
        <form
          className="flex flex-wrap items-center gap-2"
          aria-label={`Mettre de côté pour ${p.nom}`}
          onSubmit={(e) => {
            e.preventDefault();
            void bouger(1);
          }}
        >
          <input className="champ compact !w-24 text-right tabular-nums" inputMode="decimal" placeholder="50" aria-label={`Montant pour ${p.nom} (€)`} value={montant} onChange={(e) => setMontant(e.target.value)} />
          <button type="submit" className="bouton compact flex items-center gap-1 text-sm">
            <Plus aria-hidden size={14} /> Mettre de côté
          </button>
          <button type="button" className="bouton compact flex items-center gap-1 text-sm" onClick={() => bouger(-1)}>
            <Minus aria-hidden size={14} /> Reprendre
          </button>
        </form>
      )}
      {erreur && (
        <p role="alert" className="text-xs" style={{ color: "var(--alerte)" }}>
          {erreur}
        </p>
      )}
    </li>
  );
}

export default function FinancesVue({ initial, epargne, banque }: { initial: TableauBudget; epargne: EtatEpargne; banque: EtatBanque }) {
  const [t, setT] = useState(initial);
  const [e, setE] = useState(epargne);
  const [erreur, setErreur] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [projet, setProjet] = useState({ nom: "", cible: "", date: "", description: "" });
  const [frais, setFrais] = useState({ nom: "", montant: "" });
  const [livret, setLivret] = useState({ nom: "", solde: "" });

  const echec = (err: unknown) => setErreur(err instanceof ErreurApi ? err.message : "Erreur inattendue.");

  /** Appel qui renvoie l'épargne (projets, livrets) : met la vue à jour. */
  const agirEpargne: Agir = async <T,>(chemin: string, methode: string, corps?: unknown) => {
    setErreur(null);
    try {
      const r = await envoyer<EtatEpargne>(chemin, methode, corps);
      setE(r);
      return r as T;
    } catch (err) {
      echec(err);
      return null;
    }
  };

  /** Appel qui renvoie le tableau du mois ; l'épargne est recalculée (revenus, frais fixes). */
  async function agirBudget(chemin: string, methode: string, corps?: unknown) {
    setErreur(null);
    try {
      const sep = chemin.includes("?") ? "&" : "?";
      setT(await envoyer<TableauBudget>(`${chemin}${sep}mois=${t.mois}`, methode, corps));
      setE(await appel<EtatEpargne>("finances/epargne"));
      return true;
    } catch (err) {
      echec(err);
      return false;
    }
  }

  async function changerMois(n: number) {
    setErreur(null);
    try {
      const r = await appel<TableauBudget>(`finances?mois=${decalerMois(t.mois, n)}`);
      setT(r);
    } catch (err) {
      echec(err);
    }
  }

  async function creerProjet(ev: React.FormEvent) {
    ev.preventDefault();
    const cible = enCentimes(projet.cible);
    if (!projet.nom.trim()) return setErreur("Donne un nom au projet.");
    if (!cible) return setErreur("Montant visé : un nombre en euros, ex. 1 200.");
    if (await agirEpargne("finances/epargne/projets", "POST", { nom: projet.nom.trim(), cible_centimes: cible, date_cible: projet.date || null, description: projet.description.trim() || null })) {
      setMessage(`Projet ajouté : ${projet.nom.trim()}.`);
      setProjet({ nom: "", cible: "", date: "", description: "" });
    }
  }

  async function ajouterFrais(ev: React.FormEvent) {
    ev.preventDefault();
    const montant = enCentimes(frais.montant || "0");
    if (!frais.nom.trim()) return setErreur("Donne un nom au frais fixe.");
    if (montant === null) return setErreur("Montant : un nombre en euros.");
    if (await agirBudget("finances/categories", "POST", { nom: frais.nom.trim(), plafond_centimes: montant })) setFrais({ nom: "", montant: "" });
  }

  async function reglerLivret(ev: React.FormEvent) {
    ev.preventDefault();
    const solde = enCentimes(livret.solde || "0");
    if (!livret.nom.trim()) return setErreur("Donne un nom au livret (ex. Livret A).");
    if (solde === null) return setErreur("Solde : un montant en euros.");
    if (await agirEpargne("finances/epargne/livrets", "PUT", { nom: livret.nom.trim(), solde_centimes: solde })) setLivret({ nom: "", solde: "" });
  }

  const soldeComptes = banque.comptes.reduce((s, c) => s + (c.solde_centimes ?? 0), 0);
  const capacite = e.capacite_mensuelle_centimes;

  return (
    <div className="flex flex-col gap-5">
      {erreur && (
        <p role="alert" className="text-sm" style={{ color: "var(--alerte)" }}>
          {erreur}
        </p>
      )}
      <p role="status" className="sr-only">
        {message}
      </p>

      {/* Grand écran : les projets et ce qui les finance en grand (nombre d'or), le mois en colonne à droite. */}
      <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-phi">
        <div className="flex min-w-0 flex-col gap-5">
          {/* ── Projets : le cœur de la page ─────────────────────────────── */}
          <section aria-labelledby="titre-projets" className="flex flex-col gap-3">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 id="titre-projets" className={titre}>
                Projets
              </h2>
              <p className="text-sm" data-testid="capacite">
                {capacite > 0 ? (
                  <>
                    Chaque mois, tu peux mettre <strong className="tabular-nums">{euros(capacite)}</strong> de côté
                    <span className="texte-doux">
                      {" "}
                      {e.epargne_max_centimes !== null && e.epargne_max_centimes < e.reste_apres_frais_centimes
                        ? `(ton épargne possible ; il reste ${euros(e.reste_apres_frais_centimes)} après les frais fixes)`
                        : `(${euros(e.revenus_mensuels_centimes)} de revenus − ${euros(e.frais_fixes_centimes)} de frais fixes)`}
                    </span>
                  </>
                ) : (
                  <span style={{ color: e.revenus_mensuels_centimes ? "var(--attention)" : undefined }} className={e.revenus_mensuels_centimes ? "" : "texte-doux"}>
                    {e.revenus_mensuels_centimes ? `Tes frais fixes (${euros(e.frais_fixes_centimes)}) dépassent tes revenus (${euros(e.revenus_mensuels_centimes)}) : rien à mettre de côté.` : "Renseigne tes revenus et tes frais fixes plus bas : Jarvis calculera quand tes projets seront atteints."}
                  </span>
                )}
              </p>
            </div>
            <BlocPlan plan={e.plan} agir={agirEpargne} />
            {e.projets.length > 0 && (
              <ul className="grid grid-cols-1 gap-4 md:grid-cols-2" aria-label="Projets en cours">
                {e.projets.map((p) => (
                  <CarteProjet key={`${p.id}-${p.couvert_centimes}-${p.nom}-${p.cible_centimes}-${p.date_cible}`} p={p} capacite={capacite} agir={agirEpargne} />
                ))}
              </ul>
            )}
            <form onSubmit={creerProjet} className="verre bloc grid grid-cols-1 gap-3 p-5 sm:grid-cols-[1fr_9rem_11rem_auto] sm:items-end" aria-label="Nouveau projet">
              <h3 className={`${titre} sm:col-span-4`}>Nouveau projet</h3>
              <label className="flex flex-col gap-1 text-sm font-semibold">
                Nom
                <input className="champ" maxLength={60} placeholder="Permis moto, voyage en Martinique…" value={projet.nom} onChange={(ev) => setProjet({ ...projet, nom: ev.target.value })} />
              </label>
              <label className="flex flex-col gap-1 text-sm font-semibold">
                Montant visé (€)
                <input className="champ text-right tabular-nums" inputMode="decimal" placeholder="1 200" value={projet.cible} onChange={(ev) => setProjet({ ...projet, cible: ev.target.value })} />
              </label>
              <label className="flex flex-col gap-1 text-sm font-semibold">
                Pour quand (facultatif)
                <input type="date" className="champ" value={projet.date} onChange={(ev) => setProjet({ ...projet, date: ev.target.value })} />
              </label>
              <button type="submit" className="bouton bouton-principal flex items-center justify-center gap-2">
                <Plus aria-hidden size={18} /> Ajouter
              </button>
              <label className="flex flex-col gap-1 text-sm font-semibold sm:col-span-4">
                Descriptif (facultatif)
                <input className="champ" maxLength={500} placeholder="Ce qu'il faut acheter ou prévoir" value={projet.description} onChange={(ev) => setProjet({ ...projet, description: ev.target.value })} />
              </label>
              <p className="texte-doux text-xs sm:col-span-4">Sans date, Jarvis estime quand le projet sera prêt. Les projets sont financés l&apos;un après l&apos;autre : ceux dont la date est la plus proche d&apos;abord, puis ceux sans date.</p>
            </form>
          </section>

          {/* ── Livrets : saisis à la main, la banque ne les partage pas ── */}
          <section aria-labelledby="titre-livrets" className="verre bloc flex flex-col gap-3 p-5">
            <h2 id="titre-livrets" className={titre}>
              Livrets
            </h2>
            {e.livrets.length === 0 ? (
              <p className="texte-doux text-sm">Ta banque ne partage pas tes livrets : ajoute-les ici, puis mets leur solde à jour une fois par mois.</p>
            ) : (
              <ul className="flex flex-col gap-1" aria-label="Livrets">
                {e.livrets.map((l) => (
                  <li key={l.id} className="flex items-center gap-2 text-sm">
                    <span className="min-w-0 flex-1 truncate font-semibold">{l.nom}</span>
                    <span className="texte-doux text-xs">au {jourCourt(l.maj_le)}</span>
                    <ChampMontant key={`${l.id}-${l.solde_centimes}`} label={`Solde ${l.nom} (€)`} centimes={l.solde_centimes} enregistrer={(c) => agirEpargne("finances/epargne/livrets", "PUT", { nom: l.nom, solde_centimes: c })} />
                    <button type="button" className="texte-doux grid place-items-center rounded p-0.5 hover:text-[var(--alerte)] pointer-coarse:size-11" aria-label={`Retirer le livret ${l.nom}`} onClick={() => agirEpargne(`finances/epargne/livrets/${l.id}`, "DELETE")}>
                      <Trash2 aria-hidden size={14} />
                    </button>
                  </li>
                ))}
              </ul>
            )}
            <form onSubmit={reglerLivret} className="grid grid-cols-[1fr_7rem] items-end gap-2 border-t border-[var(--bord-verre)] pt-3 sm:grid-cols-[1fr_7rem_auto]" aria-label="Nouveau livret">
              <h3 className="col-span-full text-sm font-bold">Nouveau livret</h3>
              <label className="flex flex-col gap-1 text-xs font-semibold">
                Nom
                <input className="champ compact text-sm" placeholder="Livret A, LDD, LEP…" maxLength={60} value={livret.nom} onChange={(ev) => setLivret({ ...livret, nom: ev.target.value })} />
              </label>
              <label className="flex flex-col gap-1 text-xs font-semibold">
                Solde (€)
                <input className="champ compact text-right text-sm" placeholder="3 450" inputMode="decimal" value={livret.solde} onChange={(ev) => setLivret({ ...livret, solde: ev.target.value })} />
              </label>
              <button type="submit" className="bouton compact col-span-full flex items-center justify-center gap-1 text-sm sm:col-span-1">
                <Plus aria-hidden size={14} /> Ajouter
              </button>
            </form>
          </section>
        </div>

        <div className="flex min-w-0 flex-col gap-5">
          {/* ── Le mois : revenus et dépenses lus à la banque ────────────── */}
          <section aria-labelledby="titre-mois" className="flex flex-col gap-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <button type="button" className="bouton pilule compact !px-2 pointer-coarse:min-w-11" aria-label="Mois précédent" onClick={() => changerMois(-1)}>
                  <ChevronLeft aria-hidden size={18} />
                </button>
                <h2 id="titre-mois" className="min-w-40 text-center text-xl font-extrabold first-letter:uppercase" aria-live="polite">
                  {nomMois(t.mois)}
                </h2>
                <button type="button" className="bouton pilule compact !px-2 pointer-coarse:min-w-11" aria-label="Mois suivant" onClick={() => changerMois(1)}>
                  <ChevronRight aria-hidden size={18} />
                </button>
              </div>
              {t.jours_restants > 0 && <p className="texte-doux text-sm">{t.jours_restants} jour{t.jours_restants > 1 ? "s" : ""} restant{t.jours_restants > 1 ? "s" : ""} dans le mois</p>}
            </div>
            <div className="grid grid-cols-2 gap-4">
              <p className="verre bloc flex flex-col gap-0.5 p-4">
                <span className="text-sm font-semibold">Entré</span>
                <span className="text-xl font-extrabold tabular-nums sm:text-2xl">{euros(t.revenus_centimes)}</span>
                <span className="texte-doux text-xs">salaire, aides, remboursements…</span>
              </p>
              <p className="verre bloc flex flex-col gap-0.5 p-4">
                <span className="text-sm font-semibold">Sorti</span>
                <span className="valeur text-xl font-extrabold tabular-nums sm:text-2xl" data-testid="depense-totale">
                  {euros(t.depense_totale_centimes)}
                </span>
                <span className="texte-doux text-xs">achats, factures, loyer (détail dans Bankin&apos;)</span>
              </p>
              <p className="verre bloc flex flex-col gap-0.5 p-4">
                <span className="text-sm font-semibold">{t.epargne_centimes < 0 ? "Manque" : "Reste"}</span>
                <span className="text-xl font-extrabold tabular-nums sm:text-2xl" style={{ color: t.epargne_centimes < 0 ? "var(--alerte)" : t.epargne_centimes > 0 ? "var(--ok)" : undefined }}>
                  {euros(t.epargne_centimes, true)}
                </span>
                <span className="texte-doux text-xs">entré − sorti, sur le mois</span>
              </p>
              <p className="verre bloc flex flex-col gap-0.5 p-4">
                <span className="text-sm font-semibold">Sur tes comptes</span>
                <span className="text-xl font-extrabold tabular-nums sm:text-2xl">{euros(soldeComptes + e.total_livrets_centimes)}</span>
                <span className="texte-doux text-xs">
                  {banque.comptes.length ? `${euros(soldeComptes)} courant + ` : ""}
                  {euros(e.total_livrets_centimes)} livrets, aujourd&apos;hui
                </span>
              </p>
            </div>
            {t.virements_internes_centimes > 0 && (
              <p className="texte-doux text-xs" data-testid="virements-internes">
                {euros(t.virements_internes_centimes)} de virements entre tes comptes (ou vers tes livrets) ne sont comptés ni en entrée ni en sortie.
              </p>
            )}
          </section>

          {/* ── Revenus et frais fixes : ce qui fixe le rythme des projets ── */}
          <section aria-labelledby="titre-revenus" className="verre bloc flex flex-col gap-3 p-5">
            <h2 id="titre-revenus" className={`${titre} flex justify-between`}>
              Revenus par mois
              <span className="tabular-nums normal-case tracking-normal text-[var(--texte)]">{euros(t.revenus_prevus_centimes)}</span>
            </h2>
            <ul className="flex flex-col gap-2" aria-label="Revenus par mois">
              {t.revenus_lignes.map((l) => (
                <LigneDetail key={`${l.id}-${l.nom}-${l.montant_centimes}`} l={l} agir={agirBudget} />
              ))}
            </ul>
            <AjoutLigne quoi="tes revenus" exemple="Bourse, freelance…" agir={agirBudget} />
            <p className="texte-doux text-xs">
              {t.revenus_prevus_centimes ? "Leur total sert au calcul des projets." : `Vides : Jarvis prend les revenus ${e.source_revenus}.`}
            </p>
          </section>

          <section aria-labelledby="titre-frais" className="verre bloc flex flex-col gap-3 p-5">
            <h2 id="titre-frais" className={`${titre} flex justify-between`}>
              Frais fixes par mois
              <span className="tabular-nums normal-case tracking-normal text-[var(--texte)]">{euros(t.frais_fixes_centimes)}</span>
            </h2>
            <ul className="flex flex-col gap-2" aria-label="Frais fixes par mois">
              {t.categories.map((c) => (
                <BlocFrais key={c.id} c={c} agir={agirBudget} />
              ))}
            </ul>
            <form onSubmit={ajouterFrais} className="flex flex-wrap gap-2 border-t border-[var(--bord-verre)] pt-3" aria-label="Ajouter un frais fixe">
              <input className="champ compact min-w-24 flex-1 text-sm" aria-label="Nom du nouveau frais fixe" placeholder="Assurance, forfait…" maxLength={60} value={frais.nom} onChange={(ev) => setFrais({ ...frais, nom: ev.target.value })} />
              <input className="champ compact !w-24 text-right text-sm" aria-label="Montant du nouveau frais fixe (€)" placeholder="€ / mois" inputMode="decimal" value={frais.montant} onChange={(ev) => setFrais({ ...frais, montant: ev.target.value })} />
              <button type="submit" className="bouton compact flex items-center gap-1 text-sm">
                <Plus aria-hidden size={14} /> Ajouter
              </button>
            </form>
          </section>

          <section aria-labelledby="titre-epargne-max" className="verre bloc flex flex-col gap-2 p-5">
            <h2 id="titre-epargne-max" className={titre}>
              Épargne possible par mois
            </h2>
            <p className="texte-doux text-xs">
              Le maximum que tu veux mettre de côté chaque mois pour tes projets. Vide : tout ce qui reste après les frais fixes ({euros(e.reste_apres_frais_centimes)}).
            </p>
            <ChampEpargneMax key={e.epargne_max_centimes ?? "vide"} centimes={e.epargne_max_centimes} agir={agirEpargne} />
          </section>

          {/* ── Grosses opérations : écarter ce qui n'est ni dépense ni revenu ── */}
          {t.operations_banque.length > 0 && <BlocOperations operations={t.operations_banque} agir={agirBudget} />}
        </div>
      </div>

      <BanqueVue
        initial={banque}
        budgetChange={() => {
          appel<TableauBudget>(`finances?mois=${t.mois}`).then(setT, () => {});
          appel<EtatEpargne>("finances/epargne").then(setE, () => {});
        }}
      />
    </div>
  );
}

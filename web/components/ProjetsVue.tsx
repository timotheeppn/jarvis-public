"use client";

import { Check, ExternalLink, Pencil, Plus, Trash2, X } from "lucide-react";
import { useState } from "react";

import Courbe from "@/components/Courbe";
import { envoyer, ErreurApi } from "@/lib/client";
import type { LienProjet, NoteProjet, Objectif, ProjetPerso, TableauProjets, TodoProjet } from "@/lib/types";

type Agir = (chemin: string, methode: string, corps?: unknown) => Promise<boolean>;

const dateCourte = (iso: string) =>
  new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`));
const aujourdhui = () => new Date().toLocaleDateString("sv-SE"); // AAAA-MM-JJ, heure locale

function Erreur({ texte }: { texte: string | null }) {
  return texte ? (
    <p role="alert" className="text-sm" style={{ color: "var(--alerte)" }}>
      {texte}
    </p>
  ) : null;
}

// ─── Liens rapides : s'ouvrent dans un nouvel onglet, modifiables sans toucher au code ───
function LiensRapides({ projet, liens, agir, nom }: { projet: string; liens: LienProjet[]; agir: Agir; nom: string }) {
  const [edition, setEdition] = useState(false);
  const [nouveau, setNouveau] = useState({ titre: "", url: "https://" });
  const [erreur, setErreur] = useState<string | null>(null);
  const urlValide = (u: string) => /^https:\/\/\S+$/.test(u.trim()) && u.trim().length > 8;

  async function ajouter(e: React.FormEvent) {
    e.preventDefault();
    if (!nouveau.titre.trim()) return setErreur("Donne un libellé au lien.");
    if (!urlValide(nouveau.url)) return setErreur("L'adresse doit commencer par https://");
    setErreur(null);
    if (await agir(`projets/${projet}/liens`, "POST", { titre: nouveau.titre.trim(), url: nouveau.url.trim() })) setNouveau({ titre: "", url: "https://" });
  }

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-xs font-bold tracking-widest uppercase texte-doux">Liens rapides</h3>
        <button type="button" className="texte-doux flex items-center gap-1 text-xs font-semibold hover:text-[var(--accent)] pointer-coarse:min-h-11" aria-pressed={edition} onClick={() => setEdition(!edition)}>
          {edition ? <Check aria-hidden size={14} /> : <Pencil aria-hidden size={14} />} {edition ? "Terminé" : "Modifier les liens"}
        </button>
      </div>
      {!edition ? (
        liens.length ? (
          <ul className="flex flex-wrap gap-2" aria-label={`Liens rapides ${nom}`}>
            {liens.map((l) => (
              <li key={l.id}>
                <a
                  href={l.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="pastille-choix inline-flex items-center gap-1.5 hover:border-[var(--accent)] hover:text-[var(--accent)]"
                  title={l.url}
                >
                  {l.titre}
                  <ExternalLink aria-hidden size={13} />
                  <span className="sr-only">(nouvel onglet)</span>
                </a>
              </li>
            ))}
          </ul>
        ) : (
          <p className="texte-doux text-sm">Aucun lien. Clique sur « Modifier les liens » pour en ajouter.</p>
        )
      ) : (
        <div className="flex flex-col gap-2">
          {liens.map((l) => (
            <LigneLien key={l.id} lien={l} agir={agir} urlValide={urlValide} />
          ))}
          <form onSubmit={ajouter} className="grid grid-cols-1 gap-2 sm:grid-cols-[1fr_1.4fr_auto]" aria-label={`Ajouter un lien ${nom}`}>
            <input className="champ compact text-sm" aria-label="Libellé du nouveau lien" placeholder="Libellé" value={nouveau.titre} onChange={(e) => setNouveau({ ...nouveau, titre: e.target.value })} />
            <input className="champ compact text-sm" aria-label="Adresse du nouveau lien" inputMode="url" value={nouveau.url} onChange={(e) => setNouveau({ ...nouveau, url: e.target.value })} />
            <button type="submit" className="bouton compact flex items-center gap-1 text-sm">
              <Plus aria-hidden size={14} /> Ajouter
            </button>
          </form>
          <Erreur texte={erreur} />
        </div>
      )}
    </div>
  );
}

function LigneLien({ lien, agir, urlValide }: { lien: LienProjet; agir: Agir; urlValide: (u: string) => boolean }) {
  const [titre, setTitre] = useState(lien.titre);
  const [url, setUrl] = useState(lien.url);
  const [erreur, setErreur] = useState<string | null>(null);
  const modifie = titre !== lien.titre || url !== lien.url;
  async function enregistrer(e: React.FormEvent) {
    e.preventDefault();
    if (!titre.trim()) return setErreur("Le libellé ne peut pas être vide.");
    if (!urlValide(url)) return setErreur("L'adresse doit commencer par https://");
    setErreur(null);
    await agir(`projet-liens/${lien.id}`, "PATCH", { titre: titre.trim(), url: url.trim() });
  }
  return (
    <form onSubmit={enregistrer} className="grid grid-cols-1 gap-2 sm:grid-cols-[1fr_1.4fr_auto_auto]" aria-label={`Lien ${lien.titre}`}>
      <input className="champ compact text-sm" aria-label={`Libellé de ${lien.titre}`} value={titre} onChange={(e) => setTitre(e.target.value)} />
      <input className="champ compact text-sm" aria-label={`Adresse de ${lien.titre}`} inputMode="url" value={url} onChange={(e) => setUrl(e.target.value)} />
      <button type="submit" className="bouton compact text-sm" disabled={!modifie}>
        Enregistrer
      </button>
      <button type="button" className="bouton compact !px-2 pointer-coarse:min-w-11" aria-label={`Supprimer le lien ${lien.titre}`} onClick={() => agir(`projet-liens/${lien.id}`, "DELETE")}>
        <Trash2 aria-hidden size={15} />
      </button>
      {erreur && (
        <span className="sm:col-span-4">
          <Erreur texte={erreur} />
        </span>
      )}
    </form>
  );
}

// ─── To-do importée (NLH) : sections repliables, prochaines tâches en premier ───
function TodoList({ todo, agir }: { todo: TodoProjet[]; agir: Agir }) {
  const [tout, setTout] = useState(false);
  if (todo.length === 0) return null;
  const sections = [...new Set(todo.map((t) => t.section))];
  const faites = todo.filter((t) => t.fait).length;
  return (
    <div className="flex flex-col gap-2">
      <h3 className="flex items-baseline justify-between text-xs font-bold tracking-widest uppercase texte-doux">
        To-do de la boutique
        <span className="valeur normal-case tracking-normal tabular-nums">
          {faites}/{todo.length} faites
        </span>
      </h3>
      <label className="flex items-center gap-2 text-xs">
        <input type="checkbox" className="h-3.5 w-3.5 accent-[var(--accent)]" checked={tout} onChange={(e) => setTout(e.target.checked)} />
        Afficher aussi les tâches faites
      </label>
      <div className="flex max-h-96 flex-col gap-1 overflow-y-auto pr-1">
        {sections.map((sec) => {
          const items = todo.filter((t) => t.section === sec && (tout || !t.fait));
          const reste = todo.filter((t) => t.section === sec && !t.fait).length;
          if (items.length === 0) return null;
          return (
            <details key={sec} open={reste > 0} className="rounded-lg">
              <summary className="cursor-pointer py-1 text-sm font-semibold">
                {sec} <span className="texte-doux text-xs tabular-nums">· {reste} à faire</span>
              </summary>
              <ul className="flex flex-col" aria-label={`To-do ${sec}`}>
                {items.map((t) => (
                  <li key={t.id} className="flex items-start gap-2 rounded-lg px-1 py-1 text-sm hover:bg-[var(--verre)]">
                    <input
                      type="checkbox"
                      id={`todo-${t.id}`}
                      className="mt-1 h-4 w-4 shrink-0 accent-[var(--accent)]"
                      checked={Boolean(t.fait)}
                      onChange={(e) => agir(`projet-todo/${t.id}`, "PATCH", { fait: e.target.checked })}
                    />
                    <label htmlFor={`todo-${t.id}`} className={t.fait ? "texte-doux line-through" : ""}>
                      {t.libelle}
                    </label>
                  </li>
                ))}
              </ul>
            </details>
          );
        })}
      </div>
    </div>
  );
}

// ─── Notes datées ───
function Notes({ projet, notes, agir, nom }: { projet: string; notes: NoteProjet[]; agir: Agir; nom: string }) {
  const [texte, setTexte] = useState("");
  const [date, setDate] = useState(aujourdhui);
  async function ajouter(e: React.FormEvent) {
    e.preventDefault();
    if (!texte.trim()) return;
    if (await agir(`projets/${projet}/notes`, "POST", { texte: texte.trim(), date })) setTexte("");
  }
  return (
    <div className="flex flex-col gap-2">
      <h3 className="text-xs font-bold tracking-widest uppercase texte-doux">Notes</h3>
      <form onSubmit={ajouter} className="flex flex-col gap-2" aria-label={`Ajouter une note ${nom}`}>
        <textarea className="champ min-h-16 text-sm" aria-label={`Nouvelle note ${nom}`} placeholder="Ce qui s'est passé, une idée, une décision…" maxLength={4000} value={texte} onChange={(e) => setTexte(e.target.value)} />
        <div className="flex flex-wrap items-center gap-2">
          <input type="date" className="champ compact !w-auto text-sm" aria-label="Date de la note" value={date} onChange={(e) => setDate(e.target.value)} />
          <button type="submit" className="bouton compact flex items-center gap-1 text-sm" disabled={!texte.trim()}>
            <Plus aria-hidden size={14} /> Noter
          </button>
        </div>
      </form>
      {notes.length > 0 && (
        <ul className="flex max-h-64 flex-col gap-2 overflow-y-auto pr-1" aria-label={`Notes ${nom}`}>
          {notes.map((n) => (
            <li key={n.id} className="group flex items-start gap-2 rounded-xl bg-[var(--verre)] px-3 py-2 text-sm">
              <span className="texte-doux w-24 shrink-0 text-xs tabular-nums">{dateCourte(n.date_note)}</span>
              <span className="min-w-0 flex-1 whitespace-pre-line">{n.texte}</span>
              <button type="button" className="texte-doux grid grid-cols-1 place-items-center rounded-lg p-0.5 hover:text-[var(--alerte)] pointer-coarse:size-11" aria-label={`Supprimer la note du ${dateCourte(n.date_note)}`} onClick={() => agir(`projet-notes/${n.id}`, "DELETE")}>
                <X aria-hidden size={14} />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

// ─── Autre projet : phases et tâches ───
function CarteProjet({ p, agir, objectifs }: { p: ProjetPerso; agir: Agir; objectifs: Objectif[] }) {
  const [phase, setPhase] = useState("");
  const [taches, setTaches] = useState<Record<number, string>>({});
  const pct = p.total ? Math.round((100 * p.faites) / p.total) : 0;
  const objectif = objectifs.find((o) => o.id === p.objectif_id);
  return (
    <article className="verre bloc flex flex-col gap-4 p-5" aria-label={p.titre}>
      <header className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-xl font-extrabold">{p.titre}</h2>
          <p className="texte-doux text-xs">
            {p.statut === "en_pause" ? "En pause · " : ""}
            {objectif ? `Objectif : ${objectif.titre}` : "Sans objectif lié"}
          </p>
        </div>
        <select
          className="champ compact !w-auto text-sm"
          aria-label={`Statut de ${p.titre}`}
          value={p.statut}
          onChange={(e) => agir(`projets/${p.id}`, "PATCH", { statut: e.target.value })}
        >
          <option value="en_cours">En cours</option>
          <option value="en_pause">En pause</option>
          <option value="termine">Terminé</option>
          <option value="abandonne">Abandonné</option>
        </select>
      </header>
      {p.description && <p className="texte-doux text-sm">{p.description}</p>}
      <div className="flex items-center gap-3">
        <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-[var(--bord-verre)]" role="img" aria-label={`${p.titre} : ${pct} % des tâches faites`}>
          <span className="barre block h-full rounded-full bg-[var(--accent)]" style={{ width: `${pct}%` }} />
        </span>
        <span className="valeur text-sm font-extrabold tabular-nums">{pct} %</span>
      </div>
      {p.phases.map((ph) => (
        <section key={ph.id} className="flex flex-col gap-1" aria-label={`Phase ${ph.titre}`}>
          <h3 className="flex items-baseline justify-between text-sm font-bold">
            {ph.titre}
            <span className="texte-doux text-xs tabular-nums">
              {ph.faites}/{ph.total}
            </span>
          </h3>
          <ul className="flex flex-col">
            {ph.taches.map((t) => (
              <li key={t.id} className="flex items-center gap-2 rounded-lg px-1 py-1 text-sm hover:bg-[var(--verre)]">
                <input type="checkbox" id={`pt-${t.id}`} className="h-4 w-4 accent-[var(--accent)]" checked={Boolean(t.fait)} onChange={(e) => agir(`projet-taches/${t.id}`, "PATCH", { fait: e.target.checked })} />
                <label htmlFor={`pt-${t.id}`} className={t.fait ? "texte-doux line-through" : ""}>
                  {t.libelle}
                </label>
              </li>
            ))}
          </ul>
          <form
            className="flex gap-2"
            onSubmit={async (e) => {
              e.preventDefault();
              const v = (taches[ph.id] ?? "").trim();
              if (v && (await agir(`projet-phases/${ph.id}/taches`, "POST", { titre: v }))) setTaches({ ...taches, [ph.id]: "" });
            }}
          >
            <input className="champ compact text-sm" aria-label={`Nouvelle tâche dans ${ph.titre}`} placeholder="Nouvelle tâche… (Entrée)" value={taches[ph.id] ?? ""} onChange={(e) => setTaches({ ...taches, [ph.id]: e.target.value })} />
          </form>
        </section>
      ))}
      <form
        className="flex gap-2"
        onSubmit={async (e) => {
          e.preventDefault();
          if (phase.trim() && (await agir(`projets/${p.id}/phases`, "POST", { titre: phase.trim() }))) setPhase("");
        }}
      >
        <input className="champ compact text-sm" aria-label={`Nouvelle phase de ${p.titre}`} placeholder="Nouvelle phase (ex. Maquettes)" value={phase} onChange={(e) => setPhase(e.target.value)} />
        <button type="submit" className="bouton compact shrink-0 text-sm" disabled={!phase.trim()}>
          Ajouter la phase
        </button>
      </form>
      <LiensRapides projet={String(p.id)} liens={p.liens} agir={agir} nom={p.titre} />
      <Notes projet={String(p.id)} notes={p.notes} agir={agir} nom={p.titre} />
    </article>
  );
}

export default function ProjetsVue({ initial, objectifs }: { initial: TableauProjets; objectifs: Objectif[] }) {
  const [t, setT] = useState(initial);
  const [erreur, setErreur] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [avancee, setAvancee] = useState(initial.nlh.avancement_jour ?? "");
  const [pct, setPct] = useState(initial.nlh.pct_jour != null ? String(initial.nlh.pct_jour) : "");
  const [nouveau, setNouveau] = useState({ titre: "", description: "", objectif: "" });

  const agir: Agir = async (chemin, methode, corps) => {
    setErreur(null);
    try {
      setT(await envoyer<TableauProjets>(chemin, methode, corps));
      return true;
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : "Erreur inattendue.");
      return false;
    }
  };

  async function noterNlh(e: React.FormEvent) {
    e.preventDefault();
    const n = pct.trim() === "" ? null : Number(pct);
    if (n !== null && (!Number.isInteger(n) || n < 0 || n > 100)) return setErreur("Avancement : un nombre entier entre 0 et 100.");
    if (await agir("projets/nlh/jour", "PUT", { nlh_avancement: avancee, nlh_pct: n })) setMessage("Avancée NLH du jour enregistrée.");
  }

  async function creer(e: React.FormEvent) {
    e.preventDefault();
    if (!nouveau.titre.trim()) return setErreur("Donne un nom au projet.");
    const ok = await agir("projets", "POST", {
      titre: nouveau.titre.trim(),
      description: nouveau.description.trim() || null,
      objectif_id: nouveau.objectif ? Number(nouveau.objectif) : null,
    });
    if (ok) {
      setNouveau({ titre: "", description: "", objectif: "" });
      setMessage("Projet créé.");
    }
  }

  const nlh = t.nlh;
  return (
    <div className="flex flex-col gap-5">
      <Erreur texte={erreur} />
      <p role="status" className="sr-only">
        {message}
      </p>

      {/* NLH en premier */}
      <article className="verre bloc grid grid-cols-1 gap-5 p-5 lg:grid-cols-[minmax(0,1.618fr)_minmax(0,1fr)]" aria-label="NLH">
        <div className="flex flex-col gap-4">
          <header className="flex items-end justify-between gap-3">
            <div>
              <p className="text-xs font-bold tracking-widest uppercase texte-doux">Projet principal</p>
              <h2 className="text-2xl font-extrabold">NLH — Nous les Hommes</h2>
            </div>
            <p className="valeur text-3xl font-extrabold tabular-nums">{nlh.pct_actuel != null ? `${nlh.pct_actuel} %` : "—"}</p>
          </header>
          <span className="h-2 overflow-hidden rounded-full bg-[var(--bord-verre)]" role="img" aria-label={`NLH : ${nlh.pct_actuel ?? 0} % d'avancement`}>
            <span className="barre block h-full rounded-full bg-[var(--accent)]" style={{ width: `${nlh.pct_actuel ?? 0}%` }} />
          </span>
          <LiensRapides projet="nlh" liens={nlh.liens} agir={agir} nom="NLH" />
          <TodoList todo={nlh.todo} agir={agir} />
          <form onSubmit={noterNlh} className="grid grid-cols-1 gap-3 sm:grid-cols-[1fr_7rem_auto] sm:items-end" aria-label="Avancée NLH du jour">
            <label className="flex flex-col gap-1 text-sm font-semibold">
              Avancée du jour
              <input className="champ" value={avancee} maxLength={2000} placeholder="Fiches produit, photos, emailing…" onChange={(e) => setAvancee(e.target.value)} />
            </label>
            <label className="flex flex-col gap-1 text-sm font-semibold">
              Avancement (%)
              <input className="champ" inputMode="numeric" value={pct} onChange={(e) => setPct(e.target.value.replace(/\D/g, "").slice(0, 3))} />
            </label>
            <button type="submit" className="bouton bouton-principal">
              Enregistrer
            </button>
          </form>
          <Notes projet="nlh" notes={nlh.notes} agir={agir} nom="NLH" />
        </div>
        <div className="flex flex-col gap-4">
          <Courbe titre="Avancement NLH" periode="90 jours" points={nlh.historique.map((h) => ({ date: h.date, valeur: h.pct }))} format={(v) => `${Math.round(v)} %`} />
          <div className="flex flex-col gap-2">
            <h3 className="text-xs font-bold tracking-widest uppercase texte-doux">Historique</h3>
            {nlh.historique.length === 0 ? (
              <p className="texte-doux text-sm">Rien de noté sur 90 jours.</p>
            ) : (
              <ul className="flex max-h-72 flex-col gap-1 overflow-y-auto pr-1 text-sm" aria-label="Historique NLH">
                {[...nlh.historique].reverse().map((h) => (
                  <li key={h.date} className="flex gap-2 rounded-lg px-2 py-1 hover:bg-[var(--verre)]">
                    <span className="texte-doux w-24 shrink-0 text-xs tabular-nums">{dateCourte(h.date)}</span>
                    <span className="min-w-0 flex-1">{h.avancement ?? "—"}</span>
                    <span className="shrink-0 font-bold tabular-nums">{h.pct != null ? `${h.pct} %` : ""}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </article>

      {/* Autres projets */}
      <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
        {t.projets.map((p) => (
          <CarteProjet key={p.id} p={p} agir={agir} objectifs={objectifs} />
        ))}
        <form onSubmit={creer} className="verre bloc flex flex-col gap-3 p-5" aria-label="Nouveau projet">
          <h2 className="text-xs font-bold tracking-widest uppercase texte-doux">Nouveau projet</h2>
          <label className="flex flex-col gap-1 text-sm font-semibold">
            Nom
            <input className="champ" maxLength={200} value={nouveau.titre} onChange={(e) => setNouveau({ ...nouveau, titre: e.target.value })} />
          </label>
          <label className="flex flex-col gap-1 text-sm font-semibold">
            Objectif lié (facultatif)
            <select className="champ" value={nouveau.objectif} onChange={(e) => setNouveau({ ...nouveau, objectif: e.target.value })}>
              <option value="">Aucun</option>
              {objectifs.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.titre}
                </option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-sm font-semibold">
            Description (facultative)
            <textarea className="champ min-h-16" maxLength={2000} value={nouveau.description} onChange={(e) => setNouveau({ ...nouveau, description: e.target.value })} />
          </label>
          <button type="submit" className="bouton bouton-principal flex items-center justify-center gap-2">
            <Plus aria-hidden size={18} /> Créer le projet
          </button>
        </form>
      </div>
    </div>
  );
}

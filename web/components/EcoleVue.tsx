"use client";

import { CircleCheck, Circle, ExternalLink, Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import { envoyer, ErreurApi } from "@/lib/client";
import type { PlanRevisions, TableauEcole, TravailEcole } from "@/lib/types";

type Agir = (chemin: string, methode: string, corps?: unknown) => Promise<boolean>;

const dateCourte = (iso: string) =>
  new Intl.DateTimeFormat("fr-FR", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(`${iso.slice(0, 10)}T00:00:00Z`));

function echeance(t: TravailEcole) {
  const j = t.jours_restants;
  if (t.statut === "fait" || j === null) return { texte: dateCourte(t.date_echeance), couleur: undefined };
  if (j < 0) return { texte: `En retard (${dateCourte(t.date_echeance)})`, couleur: "var(--alerte)" };
  if (j === 0) return { texte: "Aujourd'hui", couleur: "var(--attention)" };
  if (j === 1) return { texte: "Demain", couleur: "var(--attention)" };
  return { texte: `${dateCourte(t.date_echeance)} · dans ${j} j`, couleur: undefined };
}

/** Plan de révisions : lien vers le plan complet, avancement et séances du jour (à cocher dans les tâches). */
function Revisions({ p }: { p: PlanRevisions }) {
  const pct = p.total ? Math.round((p.faites / p.total) * 100) : 0;
  return (
    <section aria-labelledby={`plan-${p.plan}`} className="verre bloc flex flex-col gap-3 p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 id={`plan-${p.plan}`} className="text-xs font-bold tracking-widest uppercase texte-doux">
            Plan de révisions
          </h2>
          <p className="truncate font-extrabold">{p.nom}</p>
        </div>
        {p.source && (
          <a href={p.source} target="_blank" rel="noopener noreferrer" className="bouton compact flex shrink-0 items-center gap-1.5 !px-3 text-sm pointer-coarse:min-h-11">
            Ouvrir le plan <ExternalLink aria-hidden size={14} />
          </a>
        )}
      </div>
      <div>
        <div className="h-2 overflow-hidden rounded-full bg-[var(--verre-fort)]" role="progressbar" aria-valuemin={0} aria-valuemax={p.total} aria-valuenow={p.faites} aria-label="Séances faites">
          <div className="h-full rounded-full bg-[var(--accent)]" style={{ width: `${pct}%` }} />
        </div>
        <p className="texte-doux mt-1 text-xs">
          {p.faites} séance{p.faites > 1 ? "s" : ""} faite{p.faites > 1 ? "s" : ""} sur {p.total}
          {p.fin ? ` · jusqu'au ${dateCourte(p.fin)}` : ""}
        </p>
      </div>
      {p.aujourdhui.length > 0 ? (
        <ul className="flex flex-col gap-1" aria-label="Séances du jour">
          {p.aujourdhui.map((s) => (
            <li key={s.titre} className={`flex items-start gap-2 text-sm ${s.fait ? "texte-doux line-through" : ""}`}>
              {s.fait ? <CircleCheck aria-label="faite" size={16} className="mt-0.5 shrink-0 text-[var(--ok)]" /> : <Circle aria-label="à faire" size={16} className="texte-doux mt-0.5 shrink-0" />}
              {s.titre}
            </li>
          ))}
        </ul>
      ) : (
        <p className="texte-doux text-sm">Pas de séance prévue aujourd&apos;hui.</p>
      )}
      <p className="texte-doux text-xs">Les séances du jour sont aussi des tâches : coche-les dans Jarvis ou dans Rappels.</p>
    </section>
  );
}

function Travaux({ titre, liste, agir, examens }: { titre: string; liste: TravailEcole[]; agir: Agir; examens?: boolean }) {
  return (
    <section aria-label={titre} className="verre bloc flex flex-col gap-3 p-5">
      <h2 className="text-xs font-bold tracking-widest uppercase texte-doux">{titre}</h2>
      {liste.length === 0 ? (
        <p className="texte-doux text-sm">{examens ? "Aucun examen prévu." : "Aucun devoir à rendre."}</p>
      ) : (
        <ul className="flex flex-col gap-2" aria-label={titre}>
          {liste.map((t) => {
            const e = echeance(t);
            return (
              <li key={t.id} className="flex flex-wrap items-center gap-3 rounded-xl bg-[var(--verre)] px-3 py-2 text-sm">
                <input
                  type="checkbox"
                  id={`tr-${t.id}`}
                  className="h-4 w-4 accent-[var(--accent)]"
                  checked={t.statut === "fait"}
                  aria-label={`${t.titre} ${examens ? "passé" : "fait"}`}
                  onChange={(ev) => agir(`ecole/travaux/${t.id}`, "PATCH", { fait: ev.target.checked })}
                />
                <label htmlFor={`tr-${t.id}`} className="min-w-0 flex-1 basis-40">
                  <span className={`block min-w-0 [overflow-wrap:anywhere] font-semibold ${t.statut === "fait" ? "texte-doux line-through" : ""}`}>{t.titre}</span>
                  <span className="block text-xs" style={{ color: e.couleur ?? "var(--texte-doux)" }}>
                    {t.cours_code ? `${t.cours_code} · ` : ""}
                    {e.texte}
                  </span>
                </label>
                {examens && (
                  <input
                    className="champ compact !w-24 text-center text-sm tabular-nums"
                    aria-label={`Note de ${t.titre}`}
                    placeholder="Note"
                    defaultValue={t.note_obtenue ?? ""}
                    maxLength={20}
                    onBlur={(ev) => ev.target.value !== (t.note_obtenue ?? "") && agir(`ecole/travaux/${t.id}`, "PATCH", { note_obtenue: ev.target.value })}
                  />
                )}
                <button type="button" className="texte-doux grid grid-cols-1 place-items-center rounded p-0.5 hover:text-[var(--alerte)] pointer-coarse:size-11" aria-label={`Supprimer ${t.titre}`} onClick={() => agir(`ecole/travaux/${t.id}`, "DELETE")}>
                  <Trash2 aria-hidden size={15} />
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

export default function EcoleVue({ initial }: { initial: TableauEcole }) {
  const [t, setT] = useState(initial);
  const [erreur, setErreur] = useState<string | null>(null);
  const [travail, setTravail] = useState({ genre: "devoir", titre: "", date_echeance: "", cours_id: "" });
  const [cours, setCours] = useState({ code: "", intitule: "", semestre: "" });

  const agir: Agir = async (chemin, methode, corps) => {
    setErreur(null);
    try {
      setT(await envoyer<TableauEcole>(chemin, methode, corps));
      return true;
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : "Erreur inattendue.");
      return false;
    }
  };

  async function ajouterTravail(e: React.FormEvent) {
    e.preventDefault();
    if (!travail.titre.trim()) return setErreur("Donne un intitulé (ex. TD 3, médian).");
    if (!travail.date_echeance) return setErreur("Choisis la date de rendu ou d'examen.");
    const ok = await agir("ecole/travaux", "POST", { ...travail, titre: travail.titre.trim(), cours_id: travail.cours_id ? Number(travail.cours_id) : null });
    if (ok) setTravail({ ...travail, titre: "", date_echeance: "" });
  }

  async function ajouterCours(e: React.FormEvent) {
    e.preventDefault();
    if (!cours.code.trim() || !cours.intitule.trim() || !cours.semestre.trim()) return setErreur("Code, intitulé et semestre sont obligatoires.");
    if (await agir("ecole/cours", "POST", cours)) setCours({ ...cours, code: "", intitule: "" });
  }

  const enCours = t.cours.filter((c) => c.en_cours);
  const aRendre = t.devoirs.filter((d) => d.statut !== "fait");
  const rendus = t.devoirs.filter((d) => d.statut === "fait");

  return (
    <div className="flex flex-col gap-5">
      {erreur && (
        <p role="alert" className="text-sm" style={{ color: "var(--alerte)" }}>
          {erreur}
        </p>
      )}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1.618fr)_minmax(0,1fr)]">
        <div className="flex flex-col gap-5">
          <form onSubmit={ajouterTravail} className="verre bloc grid grid-cols-1 gap-3 p-5 sm:grid-cols-[auto_1fr]" aria-label="Ajouter un devoir ou un examen">
            <div role="radiogroup" aria-label="Type" className="segment self-end">
              {(["devoir", "examen"] as const).map((g) => (
                <button key={g} type="button" role="radio" aria-checked={travail.genre === g} onClick={() => setTravail({ ...travail, genre: g })}>
                  {g === "devoir" ? "Devoir" : "Examen"}
                </button>
              ))}
            </div>
            <label className="flex flex-col gap-1 text-sm font-semibold">
              Intitulé
              <input className="champ" maxLength={200} placeholder={travail.genre === "devoir" ? "TD 3, rapport de projet…" : "Médian, final…"} value={travail.titre} onChange={(e) => setTravail({ ...travail, titre: e.target.value })} />
            </label>
            <label className="flex flex-col gap-1 text-sm font-semibold">
              {travail.genre === "devoir" ? "À rendre le" : "Date de l'examen"}
              <input type="date" className="champ" value={travail.date_echeance} onChange={(e) => setTravail({ ...travail, date_echeance: e.target.value })} />
            </label>
            <label className="flex flex-col gap-1 text-sm font-semibold">
              Cours (facultatif)
              <select className="champ" value={travail.cours_id} onChange={(e) => setTravail({ ...travail, cours_id: e.target.value })}>
                <option value="">Aucun</option>
                {enCours.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.code} — {c.intitule}
                  </option>
                ))}
              </select>
            </label>
            <button type="submit" className="bouton bouton-principal flex items-center justify-center gap-2 sm:col-span-2">
              <Plus aria-hidden size={18} /> Ajouter {travail.genre === "devoir" ? "le devoir" : "l'examen"}
            </button>
            <p className="texte-doux text-xs sm:col-span-2">Jarvis te le rappelle dans « Ce que Jarvis remarque » le jour venu, et s&apos;il est en retard.</p>
          </form>
          <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
            <Travaux titre="Devoirs à rendre" liste={aRendre} agir={agir} />
            <Travaux titre="Examens" liste={t.examens} agir={agir} examens />
          </div>
          {rendus.length > 0 && <Travaux titre="Devoirs rendus" liste={rendus} agir={agir} />}
        </div>

        <div className="flex flex-col gap-5">
          {t.revisions?.map((p) => <Revisions key={p.plan} p={p} />)}
          <section aria-labelledby="titre-cours" className="verre bloc flex flex-col gap-3 p-5">
            <h2 id="titre-cours" className="text-xs font-bold tracking-widest uppercase texte-doux">
              Cours
            </h2>
            {t.cours.length === 0 ? (
              <p className="texte-doux text-sm">Aucun cours. Ajoute ceux de ton semestre ci-dessous.</p>
            ) : (
              <ul className="flex flex-col gap-1" aria-label="Cours">
                {t.cours.map((c) => (
                  <li key={c.id} className={`flex items-center gap-2 rounded-lg px-2 py-1 text-sm ${c.en_cours ? "" : "texte-doux"}`}>
                    <span className="w-14 shrink-0 font-bold tabular-nums">{c.code}</span>
                    <span className="min-w-0 flex-1 truncate">{c.intitule}</span>
                    <span className="texte-doux text-xs">{c.semestre}</span>
                    <label className="flex items-center gap-1 text-xs">
                      <input type="checkbox" className="h-3.5 w-3.5 accent-[var(--accent)]" checked={Boolean(c.en_cours)} onChange={(e) => agir(`ecole/cours/${c.id}`, "PATCH", { en_cours: e.target.checked })} />
                      en cours
                    </label>
                  </li>
                ))}
              </ul>
            )}
            <form onSubmit={ajouterCours} className="grid grid-cols-[5rem_minmax(0,1fr)] gap-2" aria-label="Ajouter un cours">
              <input className="champ compact text-sm" aria-label="Code du cours" placeholder="MT01" maxLength={20} value={cours.code} onChange={(e) => setCours({ ...cours, code: e.target.value })} />
              <input className="champ compact text-sm" aria-label="Intitulé du cours" placeholder="Intitulé" maxLength={200} value={cours.intitule} onChange={(e) => setCours({ ...cours, intitule: e.target.value })} />
              <input className="champ compact text-sm" aria-label="Semestre" placeholder="A26" maxLength={40} value={cours.semestre} onChange={(e) => setCours({ ...cours, semestre: e.target.value })} />
              <button type="submit" className="bouton compact flex items-center justify-center gap-1 text-sm">
                <Plus aria-hidden size={14} /> Ajouter le cours
              </button>
            </form>
          </section>

          <section aria-labelledby="titre-notions" className="verre bloc flex flex-col gap-3 p-5">
            <h2 id="titre-notions" className="text-xs font-bold tracking-widest uppercase texte-doux">
              Notions apprises (30 jours, depuis le journal)
            </h2>
            {t.notions.length === 0 ? (
              <p className="texte-doux text-sm">Rien de noté. Remplis « Notions apprises » dans ton journal.</p>
            ) : (
              <ul className="flex max-h-80 flex-col gap-2 overflow-y-auto pr-1" aria-label="Notions apprises">
                {t.notions.map((n) => (
                  <li key={n.date} className="rounded-xl bg-[var(--verre)] px-3 py-2 text-sm">
                    <span className="texte-doux block text-xs">{dateCourte(n.date)}</span>
                    <span className="whitespace-pre-line">{n.notions}</span>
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

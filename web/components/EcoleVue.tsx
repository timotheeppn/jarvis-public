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

const aujourdhuiLocal = () => new Date().toLocaleDateString("sv-SE"); // AAAA-MM-JJ, heure locale
const enHeures = (min: number) => (min < 60 ? `${min} min` : `${Math.floor(min / 60)} h${min % 60 ? ` ${String(min % 60).padStart(2, "0")}` : ""}`);

/** Plan de révisions : temps fait par UV, séances du jour et suite recalculée ; on peut dire ce qu'on a révisé. */
function Revisions({ p, agir }: { p: PlanRevisions; agir: Agir }) {
  const [saisie, setSaisie] = useState({ uv: p.uvs[0]?.uv ?? "", date: "", duree: "60" });
  const [note, setNote] = useState("");
  const total = p.uvs.reduce((s, u) => s + u.prevues_min, 0);
  const faites = p.uvs.reduce((s, u) => s + Math.min(u.faites_min, u.prevues_min), 0);
  const pct = total ? Math.round((faites / total) * 100) : 0;

  async function noter(e: React.FormEvent) {
    e.preventDefault();
    setNote("");
    const date = saisie.date || aujourdhuiLocal();
    if (await agir("ecole/revisions", "POST", { uv: saisie.uv, date, minutes: Number(saisie.duree) })) setNote(`Noté : ${saisie.uv}, ${dateCourte(date)}, ${enHeures(Number(saisie.duree))}.`);
  }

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
            Plan d&apos;origine <ExternalLink aria-hidden size={14} />
          </a>
        )}
      </div>
      <div>
        <div className="h-2 overflow-hidden rounded-full bg-[var(--verre-fort)]" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={pct} aria-label="Révisions faites">
          <div className="h-full rounded-full bg-[var(--accent)]" style={{ width: `${pct}%` }} />
        </div>
        <p className="texte-doux mt-1 text-xs">
          {enHeures(faites)} faites sur {enHeures(total)}
          {p.fin ? ` · jusqu'au ${dateCourte(p.fin)}` : ""}
        </p>
      </div>
      {!p.a_jour && <p className="text-sm">Tu as pris du retard : Jarvis redistribue les créneaux restants chaque matin, les UV en danger d&apos;abord.</p>}
      {p.a_preciser.length > 0 && (
        <p className="text-sm" style={{ color: "var(--attention)" }}>
          Quelle UV as-tu travaillée {p.a_preciser.map((q) => `${dateCourte(q.date)} (${enHeures(q.minutes)} de chrono École)`).join(", ")} ? Note-le ci-dessous.
        </p>
      )}
      <h3 className="text-sm font-bold">Aujourd&apos;hui</h3>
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
      <form onSubmit={noter} className="grid grid-cols-2 gap-2" aria-label="Noter une révision">
        <label className="flex min-w-0 flex-col gap-1 text-sm font-semibold">
          J&apos;ai révisé
          <select className="champ" value={saisie.uv} onChange={(e) => setSaisie({ ...saisie, uv: e.target.value })}>
            {p.uvs.map((u) => (
              <option key={u.uv}>{u.uv}</option>
            ))}
          </select>
        </label>
        <label className="flex min-w-0 flex-col gap-1 text-sm font-semibold">
          Temps du jour
          <select className="champ" value={saisie.duree} onChange={(e) => setSaisie({ ...saisie, duree: e.target.value })}>
            {[30, 45, 60, 90, 120, 150, 180, 240, 300, 360].map((m) => (
              <option key={m} value={m}>
                {enHeures(m)}
              </option>
            ))}
            <option value={0}>Rien (effacer)</option>
          </select>
        </label>
        <label className="flex min-w-0 flex-col gap-1 text-sm font-semibold">
          Le (aujourd&apos;hui si vide)
          <input type="date" className="champ" value={saisie.date} onChange={(e) => setSaisie({ ...saisie, date: e.target.value })} />
        </label>
        <button type="submit" className="bouton self-end">
          Noter
        </button>
      </form>
      <p role="status" className="texte-doux text-sm empty:hidden">
        {note}
      </p>
      <details>
        <summary className="flex min-h-11 cursor-pointer items-center text-sm font-bold">Temps par UV et prochains jours</summary>
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
          {p.uvs.map((u) => (
            <div key={u.uv} className="contents">
              <dt className="font-semibold">{u.uv}</dt>
              <dd className="text-right tabular-nums">
                {enHeures(u.faites_min)} / {enHeures(u.prevues_min)}
              </dd>
            </div>
          ))}
        </dl>
        <ul className="mt-3 flex flex-col gap-2 text-sm" aria-label="Prochains jours">
          {p.prochains.map((j) => (
            <li key={j.date}>
              <span className="font-semibold">{dateCourte(j.date)}</span>
              <span className="texte-doux"> : {j.seances.join(" ; ")}</span>
            </li>
          ))}
        </ul>
        {p.laisse.length > 0 && <p className="texte-doux mt-3 text-sm">Ne rentre plus dans le plan : {p.laisse.map((l) => `${l.uv} ${enHeures(l.minutes)}`).join(", ")}. Si tu révises plus, Jarvis en remet.</p>}
      </details>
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
          {t.revisions?.map((p) => <Revisions key={p.plan} p={p} agir={agir} />)}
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

"use client";

import { Check, Copy, Pause, Play, Plus, RotateCcw, Trash2, X } from "lucide-react";
import { useState } from "react";

import { envoyer, ErreurApi } from "@/lib/client";
import { formatDate } from "@/lib/dates";
import type { Demande, EtatAutomatisations, Methode, Routine } from "@/lib/types";

const JOURS = [
  ["tous", "Chaque jour"],
  ["semaine", "Du lundi au vendredi"],
  ...["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"].map((j) => [j, `Chaque ${j}`]),
  ["mois 1", "Le 1er du mois"],
  ["mois 31", "Le dernier jour du mois"],
];
const ETAPES = [
  ["rappel", "Me le rappeler"],
  ["tache", "Ajouter une tâche"],
  ["replanifier", "Refaire le plan du jour"],
  ["demander", "Demander à Claude"],
];
const EXEMPLES: Record<string, string> = { rappel: "Bouger un peu", tache: "Revue de la semaine", demander: "Quelles sont mes trois priorités demain ?" };
const CONDITIONS = [
  ["toujours", "Toujours"],
  ["pas_de_sport", "Si aucun sport n'est noté"],
  ["taches_en_retard", "S'il y a des tâches en retard"],
];
const VIDE = { nom: "", type: "rappel", texte: "", jours: "tous", heure: "18:00", condition: "toujours" };

type Faire = (chemin: string, methode: string, texte: string, corps?: unknown) => Promise<boolean>;

function Choix({ nom, valeur, options, changer }: { nom: string; valeur: string; options: string[][]; changer: (v: string) => void }) {
  return (
    <label className="flex min-w-0 flex-col gap-1 text-sm font-semibold">
      {nom}
      <select className="champ" value={valeur} onChange={(e) => changer(e.target.value)}>
        {options.map(([cle, libelle]) => (
          <option key={cle} value={cle}>
            {libelle}
          </option>
        ))}
      </select>
    </label>
  );
}

function NouvelleRoutine({ faire, envoi, fermer }: { faire: Faire; envoi: boolean; fermer: () => void }) {
  const [r, setR] = useState(VIDE);
  const maj = (champ: keyof typeof VIDE) => (v: string) => setR((avant) => ({ ...avant, [champ]: v }));

  async function creer(e: React.FormEvent) {
    e.preventDefault();
    const { type, texte, ...reste } = r;
    const etapes = [{ type, texte: type === "replanifier" ? "" : texte }];
    if (await faire("routines", "POST", `Routine « ${r.nom.trim()} » créée.`, { ...reste, etapes })) fermer();
  }

  return (
    <form onSubmit={creer} className="grid grid-cols-1 items-end gap-3 sm:grid-cols-2 lg:grid-cols-3" aria-label="Nouvelle routine" autoComplete="off">
      <label className="flex min-w-0 flex-col gap-1 text-sm font-semibold">
        Nom de la routine
        <input className="champ" required maxLength={80} placeholder="Revue du dimanche" value={r.nom} onChange={(e) => maj("nom")(e.target.value)} />
      </label>
      <Choix nom="Que faire" valeur={r.type} options={ETAPES} changer={maj("type")} />
      {r.type !== "replanifier" && (
        <label className="flex min-w-0 flex-col gap-1 text-sm font-semibold">
          Texte
          <input className="champ" required maxLength={300} placeholder={EXEMPLES[r.type]} value={r.texte} onChange={(e) => maj("texte")(e.target.value)} />
        </label>
      )}
      <Choix nom="Quels jours" valeur={r.jours} options={JOURS} changer={maj("jours")} />
      <label className="flex min-w-0 flex-col gap-1 text-sm font-semibold">
        Heure
        <input className="champ" type="time" required value={r.heure} onChange={(e) => maj("heure")(e.target.value)} />
      </label>
      <Choix nom="Condition" valeur={r.condition} options={CONDITIONS} changer={maj("condition")} />
      <button type="submit" className="bouton bouton-principal w-fit" disabled={envoi}>
        Créer la routine
      </button>
    </form>
  );
}

function CarteRoutine({ r, faire, envoi }: { r: Routine; faire: Faire; envoi: boolean }) {
  return (
    <li className="flex flex-col gap-2 py-4">
      <h3 className="font-bold break-words">
        {r.nom}
        {!r.active && <span className="texte-doux font-semibold"> (en pause)</span>}
      </h3>
      <p className="text-sm break-words first-letter:uppercase">{r.quand}</p>
      <ul className="texte-doux list-disc pl-5 text-sm break-words">
        {r.etapes.map((e, i) => (
          <li key={i}>{e}</li>
        ))}
      </ul>
      {r.dernier_compte && (
        <p className="texte-doux text-sm break-words whitespace-pre-line">
          Dernier passage : {r.dernier_compte}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <button type="button" className="bouton flex items-center gap-2 text-sm" aria-label={`Essayer ${r.nom}`} disabled={envoi} onClick={() => faire(`routines/${r.id}/lancer`, "POST", `« ${r.nom} » vient de passer.`)}>
          <Play aria-hidden size={16} /> Essayer
        </button>
        <button
          type="button"
          className="bouton flex items-center gap-2 text-sm"
          aria-label={`${r.active ? "Mettre en pause" : "Reprendre"} ${r.nom}`}
          disabled={envoi}
          onClick={() => faire(`routines/${r.id}`, "PATCH", `« ${r.nom} » ${r.active ? "en pause" : "relancée"}.`, { active: !r.active })}
        >
          {r.active ? <Pause aria-hidden size={16} /> : <RotateCcw aria-hidden size={16} />} {r.active ? "Pause" : "Reprendre"}
        </button>
        <Supprimer nom={r.nom} envoi={envoi} supprimer={() => faire(`routines/${r.id}`, "DELETE", `« ${r.nom} » supprimée.`)} />
      </div>
    </li>
  );
}

/** Suppression en deux appuis : le premier demande confirmation. */
function Supprimer({ nom, envoi, supprimer }: { nom: string; envoi: boolean; supprimer: () => void }) {
  const [sur, setSur] = useState(false);
  return (
    <button type="button" className="bouton flex items-center gap-2 text-sm" aria-label={`${sur ? "Confirmer : supprimer" : "Supprimer"} ${nom}`} disabled={envoi} onBlur={() => setSur(false)} onClick={() => (sur ? supprimer() : setSur(true))}>
      <Trash2 aria-hidden size={16} /> {sur ? "Confirmer" : "Supprimer"}
    </button>
  );
}

function CarteMethode({ m, faire, envoi }: { m: Methode; faire: Faire; envoi: boolean }) {
  const [edition, setEdition] = useState(false);
  const [quand, setQuand] = useState(m.quand);
  const [agir, setAgir] = useState(m.faire);
  const proposee = m.statut === "proposee";

  async function corriger(e: React.FormEvent) {
    e.preventDefault();
    if (await faire(`methodes/${m.id}`, "PATCH", `« ${m.titre} » corrigée.`, { quand, faire: agir })) setEdition(false);
  }

  return (
    <li className="flex flex-col gap-2 py-4">
      <h3 className="font-bold break-words">
        {m.titre}
        {proposee && <span style={{ color: "var(--accent)" }}> (à valider)</span>}
      </h3>
      {edition ? (
        <form onSubmit={corriger} className="flex flex-col gap-3" aria-label={`Corriger ${m.titre}`}>
          <label className="flex flex-col gap-1 text-sm font-semibold">
            Quand
            <textarea className="champ" required rows={2} maxLength={600} value={quand} onChange={(e) => setQuand(e.target.value)} />
          </label>
          <label className="flex flex-col gap-1 text-sm font-semibold">
            Ce que Jarvis doit faire
            <textarea className="champ" required rows={3} maxLength={600} value={agir} onChange={(e) => setAgir(e.target.value)} />
          </label>
          <button type="submit" className="bouton bouton-principal w-fit" disabled={envoi}>
            Enregistrer
          </button>
        </form>
      ) : (
        <>
          <p className="text-sm break-words">
            <span className="texte-doux">Quand :</span> {m.quand}
          </p>
          <p className="text-sm break-words">
            <span className="texte-doux">Jarvis doit :</span> {m.faire}
          </p>
        </>
      )}
      <div className="flex flex-wrap gap-2">
        {proposee && (
          <>
            <button type="button" className="bouton bouton-principal flex items-center gap-2 text-sm" aria-label={`Retenir ${m.titre}`} disabled={envoi || edition} onClick={() => faire(`methodes/${m.id}`, "PATCH", `« ${m.titre} » retenue.`, { statut: "active" })}>
              <Check aria-hidden size={16} /> Retenir
            </button>
            <button type="button" className="bouton flex items-center gap-2 text-sm" aria-label={`Refuser ${m.titre}`} disabled={envoi} onClick={() => faire(`methodes/${m.id}`, "PATCH", `« ${m.titre} » refusée : Jarvis ne la reproposera pas.`, { statut: "refusee" })}>
              <X aria-hidden size={16} /> Refuser
            </button>
          </>
        )}
        <button type="button" className="bouton text-sm" aria-label={`${edition ? "Annuler la correction de" : "Corriger"} ${m.titre}`} aria-expanded={edition} onClick={() => setEdition(!edition)}>
          {edition ? "Annuler" : "Corriger"}
        </button>
        {!proposee && <Supprimer nom={m.titre} envoi={envoi} supprimer={() => faire(`methodes/${m.id}`, "DELETE", `« ${m.titre} » oubliée.`)} />}
      </div>
    </li>
  );
}

function CarteDemande({ d, faire, envoi, dire }: { d: Demande; faire: Faire; envoi: boolean; dire: (texte: string) => void }) {
  async function copier() {
    try {
      await navigator.clipboard.writeText(d.texte);
      dire("Demande copiée : colle-la dans Claude Code.");
    } catch {
      dire("Copie impossible ici : ouvre « Voir le texte » et sélectionne-le à la main.");
    }
  }
  return (
    <li className="flex flex-col gap-2 py-4">
      <h3 className="font-bold break-words">{d.titre}</h3>
      <p className="texte-doux text-sm">
        {d.genre === "correctif" ? "Correctif" : "Évolution"}, {formatDate(d.cree_le)}
        {d.faite && ", faite"}
      </p>
      <p className="text-sm break-words whitespace-pre-line">{d.besoin}</p>
      <details>
        <summary className="flex min-h-11 cursor-pointer items-center text-sm font-semibold">Voir le texte pour Claude Code</summary>
        <p className="text-sm break-words whitespace-pre-line">{d.texte}</p>
      </details>
      <div className="flex flex-wrap gap-2">
        <button type="button" className="bouton flex items-center gap-2 text-sm" aria-label={`Copier ${d.titre}`} onClick={copier}>
          <Copy aria-hidden size={16} /> Copier
        </button>
        <button type="button" className="bouton flex items-center gap-2 text-sm" aria-label={`${d.faite ? "Rouvrir" : "Marquer faite"} ${d.titre}`} disabled={envoi} onClick={() => faire(`demandes/${d.id}`, "PATCH", d.faite ? "Demande rouverte." : "Demande faite.", { faite: !d.faite })}>
          {d.faite ? <RotateCcw aria-hidden size={16} /> : <Check aria-hidden size={16} />} {d.faite ? "Rouvrir" : "Faite"}
        </button>
        <Supprimer nom={d.titre} envoi={envoi} supprimer={() => faire(`demandes/${d.id}`, "DELETE", `« ${d.titre} » supprimée.`)} />
      </div>
    </li>
  );
}

function Section({ id, titre, vide, bouton, children }: { id: string; titre: string; vide: string | false; bouton?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="verre bloc flex flex-col gap-2 p-4" aria-labelledby={id}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id={id} className="font-extrabold">
          {titre}
        </h2>
        {bouton}
      </div>
      {vide && <p className="texte-doux text-sm">{vide}</p>}
      {children}
    </section>
  );
}

/** Page Automatisations : routines, méthodes apprises et demandes d'évolution. Chaque écriture renvoie l'état complet. */
export default function AutomatisationsVue({ initial }: { initial: EtatAutomatisations }) {
  const [etat, setEtat] = useState(initial);
  const [ajout, setAjout] = useState(false);
  const [envoi, setEnvoi] = useState(false);
  const [message, setMessage] = useState<{ erreur: boolean; texte: string } | null>(null);

  const faire: Faire = async (chemin, methode, texte, corps) => {
    setEnvoi(true);
    setMessage(null);
    try {
      setEtat(await envoyer<EtatAutomatisations>(`automatisations/${chemin}`, methode, corps));
      setMessage({ erreur: false, texte });
      return true;
    } catch (e) {
      setMessage({ erreur: true, texte: e instanceof ErreurApi ? e.message : "Erreur inattendue." });
      return false;
    } finally {
      setEnvoi(false);
    }
  };
  const liste = "flex flex-col divide-y divide-[var(--bord-verre)]";
  // À valider d'abord ; demandes faites à la fin.
  const methodes = [...etat.methodes].sort((a, b) => Number(a.statut === "active") - Number(b.statut === "active"));
  const demandes = [...etat.demandes].sort((a, b) => Number(a.faite) - Number(b.faite));

  return (
    <div className="flex flex-col gap-5">
      {message && (
        <p role={message.erreur ? "alert" : "status"} className="verre bloc sticky top-2 z-10 p-3 text-sm font-semibold" style={{ color: message.erreur ? "var(--alerte)" : "var(--accent)" }}>
          {message.texte}
        </p>
      )}
      <Section
        id="titre-routines"
        titre="Routines"
        vide={etat.routines.length === 0 && "Aucune routine. Crées-en une ici, ou dis à Jarvis « chaque dimanche à 18 h, crée la tâche revue »."}
        bouton={
          <button type="button" className="bouton flex items-center gap-2" aria-expanded={ajout} onClick={() => setAjout(!ajout)}>
            <Plus aria-hidden size={18} /> Nouvelle routine
          </button>
        }
      >
        {ajout && <NouvelleRoutine faire={faire} envoi={envoi} fermer={() => setAjout(false)} />}
        <ul className={liste}>
          {etat.routines.map((r) => (
            <CarteRoutine key={r.id} r={r} faire={faire} envoi={envoi} />
          ))}
        </ul>
      </Section>
      <Section id="titre-methodes" titre="Méthodes apprises" vide={methodes.length === 0 && "Rien pour l'instant. Quand tu corriges Jarvis ou répètes une demande, il te propose ici de retenir la façon de faire."}>
        <ul className={liste}>
          {methodes.map((m) => (
            <CarteMethode key={m.id} m={m} faire={faire} envoi={envoi} />
          ))}
        </ul>
      </Section>
      <Section id="titre-demandes" titre="Demandes pour Claude Code" vide={demandes.length === 0 && "Aucune demande. Ce que Jarvis ne sait pas faire arrive ici, prêt à copier dans Claude Code."}>
        <ul className={liste}>
          {demandes.map((d) => (
            <CarteDemande key={d.id} d={d} faire={faire} envoi={envoi} dire={(texte) => setMessage({ erreur: false, texte })} />
          ))}
        </ul>
      </Section>
    </div>
  );
}

"use client";

import { Check, Copy, Pause, Play, Plus, RotateCcw } from "lucide-react";
import { useState } from "react";

import { Annonce, type Faire, LISTE, Section, Supprimer, useGestion } from "@/components/Gestion";
import { formatDate } from "@/lib/dates";
import type { Demande, EtatAutomatisations, Routine } from "@/lib/types";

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

/** Page Automatisations : routines et demandes d'évolution. Chaque écriture renvoie l'état complet. */
export default function AutomatisationsVue({ initial }: { initial: EtatAutomatisations }) {
  const { etat, envoi, message, setMessage, faire } = useGestion(initial, "automatisations");
  const [ajout, setAjout] = useState(false);
  // Demandes faites à la fin.
  const demandes = [...etat.demandes].sort((a, b) => Number(a.faite) - Number(b.faite));

  return (
    <div className="flex flex-col gap-5">
      <Annonce message={message} />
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
        <ul className={LISTE}>
          {etat.routines.map((r) => (
            <CarteRoutine key={r.id} r={r} faire={faire} envoi={envoi} />
          ))}
        </ul>
      </Section>
      <Section id="titre-demandes" titre="Demandes pour Claude Code" vide={demandes.length === 0 && "Aucune demande. Ce que Jarvis ne sait pas faire arrive ici, prêt à copier dans Claude Code."}>
        <ul className={LISTE}>
          {demandes.map((d) => (
            <CarteDemande key={d.id} d={d} faire={faire} envoi={envoi} dire={(texte) => setMessage({ erreur: false, texte })} />
          ))}
        </ul>
      </Section>
    </div>
  );
}

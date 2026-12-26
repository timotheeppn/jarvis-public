"use client";

import { Check, Plus, X } from "lucide-react";
import { useState } from "react";

import { Annonce, type Faire, LISTE, Section, Supprimer, useGestion } from "@/components/Gestion";
import ReglesProposees from "@/components/ReglesProposees";
import type { EtatMemoire, Fait, Methode, Reglage } from "@/lib/types";

const aValiderDabord = <T extends { statut: string }>(l: T[]) => [...l].sort((a, b) => Number(a.statut === "active") - Number(b.statut === "active"));

/** Retenir ou Refuser une proposition de Jarvis. */
function Valider({ nom, bloque, repondre }: { nom: string; bloque: boolean; repondre: (statut: "active" | "refusee") => void }) {
  return (
    <>
      <button type="button" className="bouton bouton-principal flex items-center gap-2 text-sm" aria-label={`Retenir ${nom}`} disabled={bloque} onClick={() => repondre("active")}>
        <Check aria-hidden size={16} /> Retenir
      </button>
      <button type="button" className="bouton flex items-center gap-2 text-sm" aria-label={`Refuser ${nom}`} disabled={bloque} onClick={() => repondre("refusee")}>
        <X aria-hidden size={16} /> Refuser
      </button>
    </>
  );
}

function CarteFait({ f, faire, envoi }: { f: Fait; faire: Faire; envoi: boolean }) {
  const [edition, setEdition] = useState(false);
  const [texte, setTexte] = useState(f.texte);
  const proposee = f.statut === "proposee";

  async function corriger(e: React.FormEvent) {
    e.preventDefault();
    if (await faire(`faits/${f.id}`, "PATCH", "Fait corrigé.", { texte })) setEdition(false);
  }

  return (
    <li className="flex flex-col gap-2 py-3">
      {edition ? (
        <form onSubmit={corriger} className="flex flex-col gap-3" aria-label={`Corriger ${f.texte}`}>
          <label className="flex flex-col gap-1 text-sm font-semibold">
            Fait
            <textarea className="champ" required rows={2} maxLength={200} value={texte} onChange={(e) => setTexte(e.target.value)} />
          </label>
          <button type="submit" className="bouton bouton-principal w-fit" disabled={envoi}>
            Enregistrer
          </button>
        </form>
      ) : (
        <p className="break-words">
          {f.texte}
          {proposee && <span style={{ color: "var(--accent)" }}> (à valider)</span>}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        {proposee && <Valider nom={f.texte} bloque={envoi || edition} repondre={(statut) => faire(`faits/${f.id}`, "PATCH", statut === "active" ? "Retenu." : "Refusé : Jarvis ne le reproposera pas.", { statut })} />}
        <button type="button" className="bouton text-sm" aria-label={`${edition ? "Annuler la correction de" : "Corriger"} ${f.texte}`} aria-expanded={edition} onClick={() => setEdition(!edition)}>
          {edition ? "Annuler" : "Corriger"}
        </button>
        {!proposee && <Supprimer nom={f.texte} envoi={envoi} supprimer={() => faire(`faits/${f.id}`, "DELETE", "Oublié.")} />}
      </div>
    </li>
  );
}

function NouveauFait({ faire, envoi }: { faire: Faire; envoi: boolean }) {
  const [texte, setTexte] = useState("");
  async function ajouter(e: React.FormEvent) {
    e.preventDefault();
    if (await faire("faits", "POST", "Retenu.", { texte })) setTexte("");
  }
  return (
    <form onSubmit={ajouter} className="flex flex-wrap items-end gap-2" aria-label="Nouveau fait" autoComplete="off">
      <label className="flex min-w-0 flex-1 basis-60 flex-col gap-1 text-sm font-semibold">
        Ajouter un fait
        <input className="champ" required maxLength={200} placeholder="Je préfère les réponses courtes" value={texte} onChange={(e) => setTexte(e.target.value)} />
      </label>
      <button type="submit" className="bouton flex items-center gap-2" disabled={envoi}>
        <Plus aria-hidden size={18} /> Ajouter
      </button>
    </form>
  );
}

const UNITES = { heure: "", jours: "jours", minutes: "min au plus" } as const;

/** Une règle réglable : la valeur part dès qu'elle change (sortie du champ). */
function LigneReglage({ r, faire, envoi }: { r: Reglage; faire: Faire; envoi: boolean }) {
  const [valeur, setValeur] = useState(r.valeur);
  async function enregistrer(v: string) {
    if (v !== r.valeur && !(await faire(`reglages/${r.cle}`, "PUT", "Règle changée.", { valeur: v }))) setValeur(r.valeur);
  }
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 py-3">
      <label htmlFor={`reglage-${r.cle}`} className="min-w-0 flex-1 basis-52 text-sm font-semibold">
        {r.nom}
        {r.valeur !== r.defaut && <span className="texte-doux font-normal"> (au départ : {r.defaut})</span>}
      </label>
      <span className="flex items-center gap-2 text-sm">
        <input
          id={`reglage-${r.cle}`}
          className="champ !w-36"
          type={r.genre === "heure" ? "time" : "number"}
          inputMode={r.genre === "heure" ? undefined : "numeric"}
          value={valeur}
          disabled={envoi}
          onChange={(e) => setValeur(e.target.value)}
          onBlur={() => enregistrer(valeur)}
          onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
        />
        {UNITES[r.genre] && <span className="texte-doux">{UNITES[r.genre]}</span>}
      </span>
    </li>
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
          <Valider
            nom={m.titre}
            bloque={envoi || edition}
            repondre={(statut) => faire(`methodes/${m.id}`, "PATCH", statut === "active" ? `« ${m.titre} » retenue.` : `« ${m.titre} » refusée : Jarvis ne la reproposera pas.`, { statut })}
          />
        )}
        <button type="button" className="bouton text-sm" aria-label={`${edition ? "Annuler la correction de" : "Corriger"} ${m.titre}`} aria-expanded={edition} onClick={() => setEdition(!edition)}>
          {edition ? "Annuler" : "Corriger"}
        </button>
        {!proposee && <Supprimer nom={m.titre} envoi={envoi} supprimer={() => faire(`methodes/${m.id}`, "DELETE", `« ${m.titre} » oubliée.`)} />}
      </div>
    </li>
  );
}

/** Page « Ce que Jarvis sait » : tout ce qu'il utilise pour s'adapter, visible, corrigeable et effaçable. */
export default function MemoireVue({ initial }: { initial: EtatMemoire }) {
  const { etat, envoi, message, faire } = useGestion(initial, "memoire");
  return (
    <div className="flex flex-col gap-5">
      <Annonce message={message} />
      <Section id="titre-faits" titre="Sur toi" vide={etat.faits.length === 0 && "Rien pour l'instant. Dis « retiens que… » à Jarvis, ou ajoute une phrase ici. Ce qu'il propose lui-même attend ton accord."}>
        <ul className={LISTE}>
          {aValiderDabord(etat.faits).map((f) => (
            <CarteFait key={f.id} f={f} faire={faire} envoi={envoi} />
          ))}
        </ul>
        <NouveauFait faire={faire} envoi={envoi} />
      </Section>
      <Section id="titre-reglages" titre="Tes règles" vide={false}>
        <p className="texte-doux text-sm">Tu peux aussi les changer en parlant à Jarvis : « rien avant midi ».</p>
        <ReglesProposees initial={etat.proposees} />
        <ul className={LISTE}>
          {etat.reglages.map((r) => (
            <LigneReglage key={`${r.cle}-${r.valeur}`} r={r} faire={faire} envoi={envoi} />
          ))}
        </ul>
        <details>
          <summary className="flex min-h-11 cursor-pointer items-center text-sm font-semibold">Les {etat.regles.length} règles fixes de Jarvis</summary>
          <ul className="grid grid-cols-1 gap-x-8 gap-y-3 text-sm md:grid-cols-2" aria-label="Règles de Jarvis">
            {etat.regles.map((r) => (
              <li key={r.code} className="flex flex-col gap-0.5 border-t border-[var(--bord-verre)] pt-3">
                <span className="font-semibold">{r.nom}</span>
                <span className="texte-doux">
                  {r.quand} {r.alors}
                </span>
              </li>
            ))}
          </ul>
        </details>
      </Section>
      <Section id="titre-methodes" titre="Méthodes apprises" vide={etat.methodes.length === 0 && "Rien pour l'instant. Quand tu corriges Jarvis ou répètes une demande, il te propose ici de retenir la façon de faire."}>
        <ul className={LISTE}>
          {aValiderDabord(etat.methodes).map((m) => (
            <CarteMethode key={m.id} m={m} faire={faire} envoi={envoi} />
          ))}
        </ul>
      </Section>
      <Section id="titre-documents" titre="Tes documents" vide={etat.documents.length === 0 && "Aucun document. Boussole, Unfair Advantage et PAO se rangent sur le PC de Jarvis (docs/methode)."}>
        {etat.documents.map((d) => (
          <details key={d.titre}>
            <summary className="flex min-h-11 cursor-pointer items-center text-sm font-semibold">{d.titre}</summary>
            <p className="text-sm leading-relaxed break-words whitespace-pre-line">{d.texte}</p>
          </details>
        ))}
      </Section>
    </div>
  );
}

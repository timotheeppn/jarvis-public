"use client";

import { RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";

import { BoutonCopier } from "@/components/BlocCommande";
import { appel, ErreurApi } from "@/lib/client";
import type { EtatMachine, SortieCommande } from "@/lib/types";

function Sortie({ titre, s }: { titre: string; s: SortieCommande }) {
  return (
    <details className="group rounded-xl bg-[var(--verre)]" open={titre === "Services"}>
      <summary className="flex min-h-11 cursor-pointer items-center justify-between gap-2 px-3 text-sm font-semibold">
        <span>
          {titre} <code className="texte-doux ml-1 font-mono text-xs font-normal">{s.commande}</code>
        </span>
        {!s.ok && <span style={{ color: "var(--attention)" }}>indisponible</span>}
      </summary>
      <div className="flex flex-col gap-2 px-3 pb-3">
        <pre className="max-h-80 overflow-auto font-mono text-[11px] leading-snug whitespace-pre">{s.sortie || "(rien)"}</pre>
        <div>
          <BoutonCopier texte={`$ ${s.commande}\n${s.sortie}`} nom={`la sortie de ${titre}`} />
        </div>
      </div>
    </details>
  );
}

/** Ce qui tourne sur le PC de Jarvis : services, ports ouverts et programmes, chargé à l'ouverture. */
export default function MachineVue() {
  const [m, setM] = useState<EtatMachine | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [envoi, setEnvoi] = useState(false);

  async function charger() {
    setEnvoi(true);
    setErreur(null);
    try {
      setM(await appel<EtatMachine>("systeme/machine"));
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : "Erreur inattendue.");
    } finally {
      setEnvoi(false);
    }
  }
  useEffect(() => {
    void charger();
  }, []);

  return (
    <section className="verre bloc flex flex-col gap-3 p-5 text-sm lg:col-span-2" aria-labelledby="titre-machine">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="titre-machine" className="text-xs font-bold tracking-widest uppercase texte-doux">
          Ce qui tourne sur le PC {m && <span className="valeur font-normal normal-case tracking-normal">{m.machine}</span>}
        </h2>
        <button type="button" className="bouton compact flex items-center gap-1.5 text-sm" onClick={charger} disabled={envoi}>
          <RefreshCw aria-hidden size={15} className={envoi ? "animate-spin" : undefined} /> Rafraîchir
        </button>
      </div>
      {erreur && (
        <p role="alert" style={{ color: "var(--alerte)" }}>
          {erreur}
        </p>
      )}
      {m ? (
        <>
          <p className="texte-doux">
            Charge {m.charge.map((c) => c.toFixed(2).replace(".", ",")).join(" · ")}
            {m.memoire_mo.total ? ` · mémoire libre ${m.memoire_mo.libre} Mo sur ${m.memoire_mo.total}` : ""} · disque libre {m.disque_go.libre} Go sur {m.disque_go.total}
          </p>
          <Sortie titre="Services" s={m.services} />
          <Sortie titre="Ports ouverts" s={m.ports} />
          <Sortie titre="Programmes" s={m.processus} />
        </>
      ) : (
        !erreur && <p className="texte-doux">Lecture…</p>
      )}
    </section>
  );
}

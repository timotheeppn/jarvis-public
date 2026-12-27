"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ChoixMode, Compteurs, Priorites } from "@/components/SemaineMethode";
import { appel, envoyer, ErreurApi } from "@/lib/client";
import type { CartesAccueil, EtatSemaine, ModeSemaine } from "@/lib/types";

/**
 * Revue du dimanche (15 min, 30 min un dimanche sur deux), une étape par écran :
 * 1. bilan de la semaine passée ; 2. météo de la semaine qui vient et choix du mode ;
 * 3. les 3 priorités ; 4. (revue longue) planning des 2 semaines, Boussole, livrables.
 */

const jourLong = (iso: string) =>
  new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "long", timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`));

const LONGUE = ["Planifier finement les 2 semaines qui viennent", "Relire la Boussole", "Mettre à jour les livrables datés"];

export default function RevueVue() {
  const [e, setE] = useState<EtatSemaine | null>(null);
  const [accueil, setAccueil] = useState<CartesAccueil | null>(null);
  const [etape, setEtape] = useState(0);
  const [coches, setCoches] = useState<boolean[]>(LONGUE.map(() => false));
  const [erreur, setErreur] = useState<string | null>(null);

  useEffect(() => {
    appel<EtatSemaine>("semaine").then(setE, () => setErreur("Semaine indisponible."));
    appel<CartesAccueil>("accueil").then(setAccueil, () => null);
  }, []);

  if (!e) return erreur ? <p className="texte-doux">{erreur}</p> : null;
  const r = e.revue;
  const agir = async (action: () => Promise<EtatSemaine>) => {
    try {
      setE(await action());
      setErreur(null);
    } catch (x) {
      setErreur(x instanceof ErreurApi ? x.message : "Action impossible.");
    }
  };
  const changerMode = (mode: ModeSemaine) => void agir(() => envoyer<EtatSemaine>(`semaine/${r.semaine}`, "PUT", { mode }));
  const echeances = (accueil?.devoirs ?? []).filter((d) => d.jours_restants >= 0 && d.jours_restants <= 8);
  const modeChoisi = e.modes.find((m) => m.code === r.mode);

  const etapes = [
    {
      titre: `Bilan de la semaine du ${jourLong(r.bilan.semaine)}`,
      contenu: (
        <>
          <p className="texte-doux">Mode {e.modes.find((m) => m.code === r.bilan.mode)?.libelle} : ce qui a été fait face aux cibles.</p>
          <Compteurs compteurs={r.bilan.compteurs} />
          {r.bilan.priorites.some((p) => p.texte) && (
            <ul className="flex flex-col gap-1" aria-label="Priorités de la semaine passée">
              {r.bilan.priorites
                .filter((p) => p.texte)
                .map((p) => (
                  <li key={p.texte}>
                    {p.fait ? "✅" : "⬜"} {p.texte}
                  </li>
                ))}
            </ul>
          )}
        </>
      ),
    },
    {
      titre: "Météo de la semaine et mode",
      contenu: (
        <>
          {echeances.length ? (
            <ul className="flex flex-col gap-1" aria-label="Échéances des 8 prochains jours">
              {echeances.map((d) => (
                <li key={d.id}>
                  <span className="font-semibold">{jourLong(d.date)}</span> · {d.titre}
                </li>
              ))}
            </ul>
          ) : (
            <p className="texte-doux">Aucun devoir ni examen dans les 8 prochains jours.</p>
          )}
          <p>Semaine calme, chargée, examens, coup dur ? Choisis le mode :</p>
          <ChoixMode mode={r.mode} modes={e.modes} changer={changerMode} />
          {modeChoisi && (
            <div className="flex flex-col gap-1 text-sm">
              <p className="texte-doux">{modeChoisi.quand}</p>
              <ul>
                {modeChoisi.cibles.map((c) => (
                  <li key={c.code}>
                    {c.libelle} : <span className="font-semibold">{c.cible_texte}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </>
      ),
    },
    {
      titre: "Les 3 priorités",
      contenu: <Priorites semaine={r.semaine} priorites={r.priorites} apres={setE} />,
    },
    ...(r.longue
      ? [
          {
            titre: "Revue longue (un dimanche sur deux)",
            contenu: (
              <>
                <ul className="flex flex-col gap-2">
                  {LONGUE.map((t, i) => (
                    <li key={t}>
                      <label className="flex items-center gap-3">
                        <input type="checkbox" className="size-5 accent-[var(--accent)]" checked={coches[i]} onChange={(ev) => setCoches(coches.map((c, j) => (j === i ? ev.target.checked : c)))} />
                        {t}
                      </label>
                    </li>
                  ))}
                </ul>
                <p className="texte-doux text-sm">
                  Planning : <Link href="/objectifs" className="underline">Objectifs</Link> · Livrables : <Link href="/ecole" className="underline">École</Link>,{" "}
                  <Link href="/pilote" className="underline">Pilote</Link>
                </p>
              </>
            ),
          },
        ]
      : []),
  ];
  const derniere = etape === etapes.length - 1;

  return (
    <div className="flex flex-col gap-4">
      <p className="texte-doux">
        Pour la semaine du {jourLong(r.semaine)} · {r.longue ? "30 min" : "15 min"}
        {r.faite && " · revue déjà faite, tu peux la retoucher"}
      </p>
      <ol className="flex gap-2" aria-label="Étapes">
        {etapes.map((x, i) => (
          <li key={x.titre} className="min-w-0 flex-1">
            <button
              type="button"
              onClick={() => setEtape(i)}
              aria-current={i === etape ? "step" : undefined}
              aria-label={`Étape ${i + 1} : ${x.titre}`}
              className="flex min-h-11 w-full items-center"
            >
              <span aria-hidden className={`block h-2 w-full rounded-full ${i <= etape ? "bg-[var(--accent)]" : "bg-[var(--fond-2)]"}`} />
            </button>
          </li>
        ))}
      </ol>
      <section className="verre bloc flex flex-col gap-4 p-4 sm:p-5" aria-labelledby="titre-etape">
        <h2 id="titre-etape" className="text-xl font-extrabold">
          {etape + 1}. {etapes[etape].titre}
        </h2>
        {etapes[etape].contenu}
      </section>
      {erreur && <p role="alert" className="text-sm text-[var(--alerte)]">{erreur}</p>}
      <div className="flex justify-between gap-3">
        <button type="button" className="bouton" disabled={etape === 0} onClick={() => setEtape(etape - 1)}>
          Précédent
        </button>
        {derniere ? (
          <button type="button" className="bouton bouton-principal" onClick={() => void agir(() => envoyer<EtatSemaine>(`semaine/${r.semaine}/revue`, "POST"))}>
            {r.faite ? "Revue enregistrée ✓" : "Terminer la revue"}
          </button>
        ) : (
          <button type="button" className="bouton bouton-principal" onClick={() => setEtape(etape + 1)}>
            Suivant
          </button>
        )}
      </div>
    </div>
  );
}

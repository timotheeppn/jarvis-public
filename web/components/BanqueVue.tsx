"use client";

import { Landmark, RefreshCw } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { euros } from "@/lib/argent";
import { appel, envoyer, ErreurApi } from "@/lib/client";
import type { CategorieBudget, EtatBanque } from "@/lib/types";

const jourCourt = (iso: string) => new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(`${iso.slice(0, 10)}T00:00:00Z`));

/**
 * Comptes bancaires reliés par Enable Banking (lecture seule, src/services/banque.py) : soldes,
 * débits à classer dans le budget, relier ou retirer une banque. La banque renvoie ici avec
 * `?code=…&state=…` (ou `?error=…`) : la page finit la connexion puis efface ces paramètres.
 */
export default function BanqueVue({ initial, categories, budgetChange }: { initial: EtatBanque; categories: CategorieBudget[]; budgetChange: () => void }) {
  const [etat, setEtat] = useState(initial);
  const [erreur, setErreur] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [occupe, setOccupe] = useState(false);
  const [liste, setListe] = useState<{ nom: string; pays: string }[] | null>(null);
  const [choix, setChoix] = useState("");
  const [classes, setClasses] = useState<Record<number, string>>({});
  const retourTraite = useRef(false);

  async function faire<T>(action: () => Promise<T>, reussite?: (r: T) => void) {
    setErreur(null);
    setOccupe(true);
    try {
      const r = await action();
      reussite?.(r);
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : "Erreur inattendue.");
    } finally {
      setOccupe(false);
    }
  }

  // Retour de la banque : on finit la connexion une seule fois, puis on nettoie l'adresse.
  useEffect(() => {
    if (retourTraite.current) return;
    retourTraite.current = true;
    const p = new URLSearchParams(window.location.search);
    const code = p.get("code");
    const state = p.get("state");
    const refus = p.get("error");
    if (!code && !refus) return;
    window.history.replaceState(null, "", window.location.pathname);
    if (refus) {
      setErreur(`La banque n'a pas relié le compte : ${p.get("error_description") || refus}.`);
      return;
    }
    if (code && state)
      void faire(
        () => envoyer<EtatBanque>("finances/banque/retour", "POST", { code, etat: state }),
        (r) => {
          setEtat(r);
          setMessage("Comptes reliés.");
          budgetChange();
        },
      );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const defaut = String(categories.find((c) => c.nom === "Courses")?.id ?? categories[0]?.id ?? "");

  if (!etat.configuree) {
    return (
      <section aria-labelledby="titre-banque" className="verre bloc flex flex-col gap-2 p-5">
        <h2 id="titre-banque" className="text-xs font-bold tracking-widest uppercase texte-doux">
          Banque
        </h2>
        <p className="texte-doux text-sm">
          Aucune banque reliée. Jarvis peut lire tes soldes et tes opérations (lecture seule, jamais de virement) avec Enable Banking : mise en place dans <code>docs/banque.md</code>.
        </p>
      </section>
    );
  }

  return (
    <section aria-labelledby="titre-banque" className="verre bloc flex flex-col gap-4 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="titre-banque" className="text-xs font-bold tracking-widest uppercase texte-doux">
          Banque
        </h2>
        {etat.connexions.length > 0 && (
          <button
            type="button"
            className="bouton compact flex items-center gap-1 text-sm"
            disabled={occupe}
            onClick={() =>
              faire(
                () => envoyer<EtatBanque & { bilan: Record<string, number> }>("finances/banque/relever", "POST"),
                (r) => {
                  setEtat(r);
                  setMessage(`${r.bilan.nouvelles ?? 0} opération${(r.bilan.nouvelles ?? 0) > 1 ? "s" : ""} nouvelle${(r.bilan.nouvelles ?? 0) > 1 ? "s" : ""}.`);
                  budgetChange();
                },
              )
            }
          >
            <RefreshCw aria-hidden size={14} /> Relever
          </button>
        )}
      </div>
      {erreur && (
        <p role="alert" className="text-sm" style={{ color: "var(--alerte)" }}>
          {erreur}
        </p>
      )}
      <p role="status" className="texte-doux text-sm empty:hidden">
        {message}
      </p>

      {etat.comptes.length > 0 && (
        <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2" aria-label="Comptes reliés">
          {etat.comptes.map((c) => (
            <li key={c.id} className="flex items-center gap-3 rounded-xl bg-[var(--verre)] px-3 py-2">
              <Landmark aria-hidden size={18} className="texte-doux shrink-0" />
              <span className="flex min-w-0 flex-1 flex-col">
                <span className="truncate text-sm font-semibold">{c.nom}</span>
                <span className="texte-doux truncate text-xs">
                  {c.banque ?? "Banque retirée"}
                  {c.iban_fin ? ` · •••• ${c.iban_fin}` : ""}
                </span>
              </span>
              <span className="shrink-0 font-bold tabular-nums" style={(c.solde_centimes ?? 0) < 0 ? { color: "var(--alerte)" } : undefined}>
                {c.solde_centimes === null ? "—" : euros(c.solde_centimes)}
              </span>
            </li>
          ))}
        </ul>
      )}

      {etat.connexions.length > 0 && (
        <ul className="flex flex-col gap-1 text-sm" aria-label="Banques reliées">
          {etat.connexions.map((k) => (
            <li key={k.id} className="flex flex-wrap items-center gap-2">
              <span className="font-semibold">{k.banque}</span>
              <span className="texte-doux text-xs">
                {k.releve_le ? `relevé le ${jourCourt(k.releve_le)}` : "jamais relevé"}
                {k.valide_jusqua ? ` · accord jusqu'au ${jourCourt(k.valide_jusqua)}` : ""}
              </span>
              {k.erreur && (
                <span className="text-xs" style={{ color: "var(--attention)" }}>
                  {k.erreur}
                </span>
              )}
              <button
                type="button"
                className="bouton compact ml-auto text-xs"
                disabled={occupe}
                onClick={() => {
                  if (window.confirm(`Retirer l'accès à ${k.banque} ? Les opérations déjà lues restent.`)) void faire(() => envoyer<EtatBanque>(`finances/banque/connexions/${k.id}`, "DELETE"), setEtat);
                }}
              >
                Retirer
              </button>
            </li>
          ))}
        </ul>
      )}

      {liste === null ? (
        <button type="button" className="bouton compact self-start text-sm" disabled={occupe} onClick={() => faire(() => appel<{ banques: { nom: string; pays: string }[] }>("finances/banque/banques?pays=FR"), (r) => setListe(r.banques))}>
          Relier une banque
        </button>
      ) : (
        <form
          className="flex flex-wrap items-center gap-2"
          aria-label="Relier une banque"
          onSubmit={(e) => {
            e.preventDefault();
            if (choix) void faire(() => envoyer<{ url: string }>("finances/banque/connexions", "POST", { banque: choix, pays: "FR" }), (r) => window.location.assign(r.url));
          }}
        >
          <select className="champ compact min-w-0 flex-1 text-sm" aria-label="Banque à relier" value={choix} onChange={(e) => setChoix(e.target.value)}>
            <option value="">Choisis ta banque…</option>
            {liste.map((b) => (
              <option key={b.nom} value={b.nom}>
                {b.nom}
              </option>
            ))}
          </select>
          <button type="submit" className="bouton compact text-sm" disabled={occupe || !choix}>
            Continuer vers la banque
          </button>
        </form>
      )}

      {etat.a_classer.length > 0 && (
        <div className="flex flex-col gap-2 border-t border-[var(--bord-verre)] pt-3">
          <h3 className="text-sm font-bold">À classer ({etat.a_classer.length})</h3>
          <p className="texte-doux text-xs">Classe un marchand une fois : ses prochains achats iront tout seuls dans la même catégorie.</p>
          <ul className="flex max-h-96 flex-col gap-1 overflow-y-auto pr-1" aria-label="Opérations à classer" tabIndex={0}>
            {etat.a_classer.map((t) => (
              <li key={t.id} className="flex flex-wrap items-center gap-2 rounded-lg px-2 py-1.5 text-sm hover:bg-[var(--verre)]">
                <span className="texte-doux w-14 shrink-0 text-xs">{jourCourt(t.date_operation)}</span>
                <span className="min-w-0 flex-1 truncate" title={t.libelle}>
                  {t.libelle}
                </span>
                <span className="shrink-0 font-bold tabular-nums">{euros(-t.montant_centimes)}</span>
                <select className="champ compact !w-36 text-sm" aria-label={`Catégorie de « ${t.libelle} »`} value={classes[t.id] ?? defaut} onChange={(e) => setClasses({ ...classes, [t.id]: e.target.value })}>
                  {categories.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.nom}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  className="bouton compact text-xs"
                  disabled={occupe}
                  onClick={() =>
                    faire(
                      () => envoyer<EtatBanque>(`finances/banque/transactions/${t.id}/classer`, "POST", { categorie_id: Number(classes[t.id] ?? defaut) }),
                      (r) => {
                        setEtat(r);
                        budgetChange();
                      },
                    )
                  }
                >
                  Classer
                </button>
                <button type="button" className="bouton compact text-xs" disabled={occupe} aria-label={`Ignorer « ${t.libelle} »`} onClick={() => faire(() => envoyer<EtatBanque>(`finances/banque/transactions/${t.id}/ignorer`, "POST"), setEtat)}>
                  Ignorer
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

"use client";

import { Archive, Plus } from "lucide-react";
import { useRef, useState } from "react";

import { envoyer, ErreurApi } from "@/lib/client";
import type { GenreSuivi, Suivi, SuivisDuJour } from "@/lib/types";

const GENRES: { cle: GenreSuivi; libelle: string }[] = [
  { cle: "nombre", libelle: "Nombre" },
  { cle: "duree", libelle: "Durée" },
  { cle: "oui_non", libelle: "Oui / non" },
  { cle: "texte", libelle: "Texte" },
];
const EXEMPLES: Record<GenreSuivi, string> = { nombre: "3", duree: "45 ou 1h30", oui_non: "", texte: "Quelques mots…" };

const saisies = (liste: Suivi[]) => Object.fromEntries(liste.map((s) => [s.id, s.saisie]));

/**
 * « Mes suivis » de la page Journal : les champs que Tim a créés (ici ou dans la discussion), leur
 * valeur du jour, l'ajout et l'arrêt d'un suivi. Seules les valeurs changées ici partent, pour ne
 * pas effacer ce qu'un autre appareil a écrit entre-temps.
 */
export default function SuivisJour({ initial }: { initial: SuivisDuJour }) {
  const date = initial.date;
  const [suivis, setSuivis] = useState(initial.suivis);
  const [valeurs, setValeurs] = useState<Record<number, string>>(() => saisies(initial.suivis));
  const connues = useRef(saisies(initial.suivis)); // dernières valeurs connues du serveur
  const [ajout, setAjout] = useState(initial.suivis.length === 0);
  const [nom, setNom] = useState("");
  const [genre, setGenre] = useState<GenreSuivi>("nombre");
  const [unite, setUnite] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const [etat, setEtat] = useState<{ erreur: boolean; texte: string } | null>(null);

  // `garder` : ce qui est tapé mais pas encore enregistré reste à l'écran.
  async function faire(action: () => Promise<SuivisDuJour>, texte: string, garder = true) {
    setEnvoi(true);
    setEtat(null);
    try {
      const r = await action();
      const avant = connues.current;
      const recues = saisies(r.suivis);
      setValeurs((v) => ({
        ...recues,
        ...(garder ? Object.fromEntries(Object.entries(v).filter(([id, t]) => id in recues && t !== (avant[Number(id)] ?? ""))) : {}),
      }));
      connues.current = recues;
      setSuivis(r.suivis);
      setEtat({ erreur: false, texte });
      return true;
    } catch (e) {
      setEtat({ erreur: true, texte: e instanceof ErreurApi ? e.message : "Erreur inattendue." });
      return false;
    } finally {
      setEnvoi(false);
    }
  }

  function enregistrer(e: React.FormEvent) {
    e.preventDefault();
    const changees = Object.fromEntries(suivis.filter((s) => valeurs[s.id] !== connues.current[s.id]).map((s) => [s.id, valeurs[s.id]]));
    void faire(() => envoyer<SuivisDuJour>(`suivis/valeurs/${date}`, "PUT", { valeurs: changees }), "Suivis enregistrés.", false);
  }

  async function creer(e: React.FormEvent) {
    e.preventDefault();
    const ok = await faire(() => envoyer<SuivisDuJour>(`suivis?date=${date}`, "POST", { nom, genre, unite: genre === "nombre" ? unite : null }), `Suivi « ${nom.trim()} » ajouté.`);
    if (!ok) return;
    setNom("");
    setUnite("");
    setAjout(false);
  }

  const arreter = (s: Suivi) =>
    faire(() => envoyer<SuivisDuJour>(`suivis/${s.id}?date=${date}`, "DELETE"), `« ${s.nom} » arrêté. Recrée-le avec le même nom pour retrouver son historique.`);

  return (
    <section className="verre bloc flex flex-col gap-4 p-4" aria-labelledby="titre-suivis">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="titre-suivis" className="font-extrabold">
          Mes suivis
        </h2>
        <button type="button" className="bouton flex items-center gap-2" aria-expanded={ajout} onClick={() => setAjout(!ajout)}>
          <Plus aria-hidden size={18} /> Nouveau suivi
        </button>
      </div>

      {ajout && (
        <form onSubmit={creer} className="grid grid-cols-1 items-end gap-3 sm:grid-cols-[1fr_10rem_10rem_auto]" aria-label="Nouveau suivi" autoComplete="off">
          <label className="flex min-w-0 flex-col gap-1 text-sm font-semibold">
            Nom du suivi
            <input className="champ" required maxLength={60} placeholder="Cafés, méditation, pages lues…" value={nom} onChange={(e) => setNom(e.target.value)} />
          </label>
          <label className="flex min-w-0 flex-col gap-1 text-sm font-semibold">
            Type
            <select className="champ" value={genre} onChange={(e) => setGenre(e.target.value as GenreSuivi)}>
              {GENRES.map((g) => (
                <option key={g.cle} value={g.cle}>
                  {g.libelle}
                </option>
              ))}
            </select>
          </label>
          {genre === "nombre" && (
            <label className="flex min-w-0 flex-col gap-1 text-sm font-semibold">
              Unité (facultatif)
              <input className="champ" maxLength={20} placeholder="tasses" value={unite} onChange={(e) => setUnite(e.target.value)} />
            </label>
          )}
          <button type="submit" className="bouton bouton-principal sm:col-start-4" disabled={envoi}>
            Ajouter
          </button>
        </form>
      )}

      {suivis.length === 0 ? (
        <p className="texte-doux text-sm">Aucun suivi. Crées-en un ici, ou dis à Jarvis « suis mon nombre de cafés par jour ».</p>
      ) : (
        <form onSubmit={enregistrer} className="flex flex-col gap-4" aria-label="Valeurs de mes suivis" autoComplete="off">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {suivis.map((s) => {
              const props = {
                className: "champ",
                value: valeurs[s.id] ?? "",
                onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setValeurs((v) => ({ ...v, [s.id]: e.target.value })),
              };
              return (
                <div key={s.id} className="flex min-w-0 items-end gap-2">
                  <label className="flex min-w-0 flex-1 flex-col gap-1 text-sm font-semibold">
                    <span className="truncate" title={s.nom}>
                      {s.nom}
                      {s.unite ? ` (${s.unite})` : ""}
                    </span>
                    {s.genre === "oui_non" ? (
                      <select {...props}>
                        <option value="">Pas noté</option>
                        <option value="oui">Oui</option>
                        <option value="non">Non</option>
                      </select>
                    ) : (
                      <input {...props} inputMode={s.genre === "nombre" ? "decimal" : "text"} placeholder={EXEMPLES[s.genre]} maxLength={500} />
                    )}
                  </label>
                  <button type="button" className="bouton !px-3" aria-label={`Arrêter le suivi ${s.nom}`} title="Arrêter ce suivi" disabled={envoi} onClick={() => arreter(s)}>
                    <Archive aria-hidden size={18} />
                  </button>
                </div>
              );
            })}
          </div>
          <button type="submit" className="bouton w-fit" disabled={envoi}>
            Enregistrer mes suivis
          </button>
        </form>
      )}
      {etat && (
        <p role={etat.erreur ? "alert" : "status"} className="text-sm" style={{ color: etat.erreur ? "var(--alerte)" : "var(--accent)" }}>
          {etat.texte}
        </p>
      )}
    </section>
  );
}

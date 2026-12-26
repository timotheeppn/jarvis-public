import Courbe from "@/components/Courbe";
import type { SerieSuivi } from "@/lib/types";

const duree = (m: number) => {
  const r = Math.round(m);
  return r >= 60 ? `${Math.floor(r / 60)} h ${String(r % 60).padStart(2, "0")}` : `${r} min`;
};
const nombre = (v: number, unite: string | null) => `${v.toLocaleString("fr-FR", { maximumFractionDigits: 2 })}${unite ? ` ${unite}` : ""}`;
const jour = (iso: string) => new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`));

function UnSuivi({ s, jours }: { s: SerieSuivi; jours: number }) {
  if (s.genre === "nombre" || s.genre === "duree")
    return <Courbe titre={s.nom} periode={`${jours} jours`} relier points={s.serie} format={(v) => (s.genre === "duree" ? duree(v) : nombre(v, s.unite))} />;
  const notes = s.serie.filter((p) => p.valeur !== null || p.texte !== null);
  const oui = notes.filter((p) => p.valeur === 1).length;
  return (
    <div className="flex min-w-0 flex-col gap-2">
      <h3 className="texte-doux text-xs font-bold tracking-widest uppercase">{s.nom}</h3>
      {notes.length === 0 ? (
        <p className="texte-doux text-sm">Aucune donnée sur {jours} jours.</p>
      ) : s.genre === "oui_non" ? (
        <p className="text-sm">
          <span className="valeur text-2xl font-extrabold tabular-nums">{oui}</span> jour{oui > 1 ? "s" : ""} « oui » sur {notes.length} noté{notes.length > 1 ? "s" : ""}
        </p>
      ) : (
        <ul className="flex flex-col gap-1 text-sm">
          {notes
            .slice(-3)
            .reverse()
            .map((p) => (
              <li key={p.date} className="break-words">
                <span className="texte-doux">{jour(p.date)} :</span> {p.texte}
              </li>
            ))}
        </ul>
      )}
    </div>
  );
}

/** Suivis libres sur la période du Bilan : courbe, compte de « oui » ou derniers textes. */
export default function SuivisBilan({ suivis, jours }: { suivis: SerieSuivi[]; jours: number }) {
  if (suivis.length === 0) return null;
  return (
    <section className="verre bloc flex flex-col gap-4 p-5 lg:col-span-2" aria-labelledby="titre-suivis-bilan">
      <h2 id="titre-suivis-bilan" className="font-extrabold">
        Mes suivis
      </h2>
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {suivis.map((s) => (
          <UnSuivi key={s.id} s={s} jours={jours} />
        ))}
      </div>
    </section>
  );
}

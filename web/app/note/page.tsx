import ApiAbsente from "@/components/ApiAbsente";
import { RetourAujourdhui } from "@/components/Liens";
import NoteDuJour from "@/components/NoteDuJour";
import { ApiIndisponible, apiJarvis } from "@/lib/api";
import type { EtatNote } from "@/lib/cerveau";
import type { ListeObjectifs } from "@/lib/types";
import { dateChoisie, formatDate } from "@/lib/dates";

export const dynamic = "force-dynamic";

type Props = { searchParams: Promise<{ date?: string }> };

// Note du jour : on écrit en vrac, Jarvis propose, on valide. ?date=AAAA-MM-JJ pour un autre jour.
export default async function PageNote({ searchParams }: Props) {
  const choisie = dateChoisie((await searchParams).date);
  let etat: EtatNote;
  let objectifs: ListeObjectifs["objectifs"];
  try {
    [etat, { objectifs }] = await Promise.all([
      apiJarvis<EtatNote>(`cerveau/notes/${choisie ?? "aujourdhui"}`),
      apiJarvis<ListeObjectifs>("objectifs"),
    ]);
  } catch (e) {
    if (e instanceof ApiIndisponible) return <ApiAbsente detail={e.message} />;
    throw e;
  }
  return (
    <div className="mx-auto flex w-full max-w-2xl flex-col gap-5">
      <div>
        <RetourAujourdhui />
      </div>
      <header>
        <p className="texte-doux font-semibold first-letter:uppercase">{formatDate(etat.date)}</p>
        <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">Note du jour</h1>
      </header>
      {/* Jarvis de dev (scripts/dev.sh) : une note écrite ici n'arrive jamais dans le vrai Jarvis */}
      {process.env.JARVIS_ENV === "dev" && (
        <p role="note" className="rounded-xl border border-[var(--attention)] px-4 py-3 text-sm font-semibold text-[var(--attention)]">
          Jarvis de dev : cette note reste dans la base d&apos;essai. Ton vrai Jarvis (et son plan du jour) ne la verra pas.
        </p>
      )}
      <NoteDuJour initial={etat} objectifs={objectifs.filter((o) => o.statut === "actif").map((o) => ({ id: o.id, titre: o.titre }))} />
    </div>
  );
}

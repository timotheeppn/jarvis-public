import Link from "next/link";

import ApiAbsente from "@/components/ApiAbsente";
import JournalForm from "@/components/JournalForm";
import { RetourAujourdhui } from "@/components/Liens";
import SuivisJour from "@/components/SuivisJour";
import { ApiIndisponible, apiJarvis } from "@/lib/api";
import { dateChoisie, decaler, formatDate } from "@/lib/dates";
import type { Aujourdhui, Config, SuivisDuJour } from "@/lib/types";

export const dynamic = "force-dynamic";

type Props = { searchParams: Promise<{ date?: string }> };

// Le journal du jour, en petites cartes. ?date=AAAA-MM-JJ pour un autre jour.
export default async function PageJournal({ searchParams }: Props) {
  const choisie = dateChoisie((await searchParams).date);
  let jour: Aujourdhui;
  let config: Config;
  let suivis: SuivisDuJour;
  try {
    [jour, config, suivis] = await Promise.all([
      apiJarvis<Aujourdhui>(choisie ? `aujourdhui?date=${choisie}` : "aujourdhui"),
      apiJarvis<Config>("config"),
      apiJarvis<SuivisDuJour>(choisie ? `suivis?date=${choisie}` : "suivis"),
    ]);
  } catch (e) {
    if (e instanceof ApiIndisponible) return <ApiAbsente detail={e.message} />;
    throw e;
  }
  const { fait, total } = jour.progression;
  const reste = total - fait;
  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-5">
      <div>
        <RetourAujourdhui />
      </div>
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="texte-doux font-semibold first-letter:uppercase">{formatDate(jour.date)}</p>
          <h1 className="text-3xl font-extrabold sm:text-4xl tracking-tight">{choisie ? "Journal de ce jour" : "Remplir ma journée"}</h1>
          <nav aria-label="Changer de jour" className="mt-3 flex flex-wrap gap-2 text-sm font-semibold">
            <Link className="bouton pilule compact !px-3" href={`/journal?date=${decaler(jour.date, -1)}`}>
              ← Veille
            </Link>
            {choisie && (
              <>
                <Link className="bouton pilule compact !px-3" href={`/journal?date=${decaler(jour.date, 1)}`}>
                  Lendemain →
                </Link>
                <Link className="bouton pilule compact !px-3" href="/journal">
                  Revenir à aujourd&apos;hui
                </Link>
              </>
            )}
          </nav>
        </div>
        <div className="verre bloc w-full max-w-xs p-4">
          <p className="flex items-baseline justify-between text-sm">
            <span className="texte-doux font-semibold">{reste > 0 ? `${reste} champ${reste > 1 ? "s" : ""} à remplir` : "Journée complète"}</span>
            <span className="valeur text-lg font-extrabold tabular-nums">
              {fait}/{total}
            </span>
          </p>
          <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-[var(--bord-verre)]" role="img" aria-label={`${fait} champs sur ${total} remplis`}>
            <div className="barre h-full rounded-full bg-[var(--accent)]" style={{ width: `${total ? (100 * fait) / total : 0}%` }} />
          </div>
        </div>
      </header>
      <JournalForm key={jour.date} date={jour.date} journal={jour.journal} categories={config.categories_sport} />
      <SuivisJour key={`suivis-${jour.date}`} initial={suivis} />
    </div>
  );
}

import { RetourAujourdhui } from "@/components/Liens";
import PlanDuJour from "@/components/PlanDuJour";
import TachesJour from "@/components/TachesJour";
import { dateChoisie } from "@/lib/dates";

export const dynamic = "force-dynamic";

/** Le plan du jour (planificateur ; `?date=` pour un autre jour), puis le mois en grand : rendez-vous (agenda Radicale),
 * examens, devoirs et tâches hors objectif. */
export default async function PageAgenda({ searchParams }: { searchParams: Promise<{ date?: string }> }) {
  const jour = dateChoisie((await searchParams).date) ?? undefined;
  return (
    <div className="mx-auto flex max-w-[96rem] flex-col gap-5">
      <div>
        <RetourAujourdhui />
      </div>
      <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">Agenda</h1>
      {/* Grand écran : le plan du jour à gauche, le mois en grand (nombre d'or) à droite. */}
      <div className="grid grid-cols-1 items-start gap-5 xl:grid-cols-phi-inverse">
        <section className="verre bloc p-4 sm:p-5">
          <PlanDuJour jour={jour} />
        </section>
        <section className="verre bloc p-4 sm:p-5" aria-labelledby="titre-taches-libres">
          <TachesJour vueInitiale="calendrier" grand />
        </section>
      </div>
    </div>
  );
}

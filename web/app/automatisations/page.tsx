import ApiAbsente from "@/components/ApiAbsente";
import { RetourAujourdhui } from "@/components/Liens";
import AutomatisationsVue from "@/components/AutomatisationsVue";
import { ApiIndisponible, apiJarvis } from "@/lib/api";
import type { EtatAutomatisations } from "@/lib/types";

export const dynamic = "force-dynamic";

// Ce que Jarvis fait seul (routines), ce qu'il a appris (méthodes) et ce qu'il lui manque (demandes).
export default async function PageAutomatisations() {
  let etat: EtatAutomatisations;
  try {
    etat = await apiJarvis<EtatAutomatisations>("automatisations");
  } catch (e) {
    if (e instanceof ApiIndisponible) return <ApiAbsente detail={e.message} />;
    throw e;
  }
  return (
    <div className="mx-auto flex w-full max-w-7xl flex-col gap-5">
      <div>
        <RetourAujourdhui />
      </div>
      <h1 className="text-3xl font-extrabold sm:text-4xl tracking-tight">Automatisations</h1>
      <AutomatisationsVue initial={etat} />
    </div>
  );
}

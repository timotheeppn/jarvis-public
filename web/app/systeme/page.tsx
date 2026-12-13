import ApiAbsente from "@/components/ApiAbsente";
import { RetourAujourdhui } from "@/components/Liens";
import SystemeVue from "@/components/SystemeVue";
import { ApiIndisponible, apiJarvis } from "@/lib/api";
import type { EtatSysteme } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function PageSysteme() {
  let etat: EtatSysteme;
  try {
    etat = await apiJarvis<EtatSysteme>("systeme");
  } catch (e) {
    if (e instanceof ApiIndisponible) return <ApiAbsente detail={e.message} />;
    throw e;
  }
  return (
    <div className="mx-auto flex max-w-7xl flex-col gap-5">
      <div>
        <RetourAujourdhui />
      </div>
      <h1 className="text-3xl font-extrabold sm:text-4xl tracking-tight">Système</h1>
      <SystemeVue initial={etat} />
    </div>
  );
}

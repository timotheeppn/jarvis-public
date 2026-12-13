import ApiAbsente from "@/components/ApiAbsente";
import { RetourAujourdhui } from "@/components/Liens";
import PiloteVue from "@/components/PiloteVue";
import { ApiIndisponible, apiJarvis } from "@/lib/api";
import type { TableauPilote } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function PagePilote() {
  let tableau: TableauPilote;
  try {
    tableau = await apiJarvis<TableauPilote>("pilote");
  } catch (e) {
    if (e instanceof ApiIndisponible) return <ApiAbsente detail={e.message} />;
    throw e;
  }
  return (
    <div className="mx-auto flex max-w-[96rem] flex-col gap-5">
      <div>
        <RetourAujourdhui />
      </div>
      <h1 className="text-3xl font-extrabold sm:text-4xl tracking-tight">Pilote</h1>
      <PiloteVue initial={tableau} />
    </div>
  );
}

import ApiAbsente from "@/components/ApiAbsente";
import { RetourAujourdhui } from "@/components/Liens";
import EcoleVue from "@/components/EcoleVue";
import { ApiIndisponible, apiJarvis } from "@/lib/api";
import type { TableauEcole } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function PageEcole() {
  let tableau: TableauEcole;
  try {
    tableau = await apiJarvis<TableauEcole>("ecole");
  } catch (e) {
    if (e instanceof ApiIndisponible) return <ApiAbsente detail={e.message} />;
    throw e;
  }
  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-5">
      <div>
        <RetourAujourdhui />
      </div>
      <h1 className="text-3xl font-extrabold sm:text-4xl tracking-tight">École</h1>
      <EcoleVue initial={tableau} />
    </div>
  );
}

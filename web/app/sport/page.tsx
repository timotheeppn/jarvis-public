import ApiAbsente from "@/components/ApiAbsente";
import { RetourAujourdhui } from "@/components/Liens";
import SanteMesures from "@/components/SanteMesures";
import SportVue from "@/components/SportVue";
import { ApiIndisponible, apiJarvis } from "@/lib/api";
import type { MesureSante, TableauSport } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function PageSport() {
  let tableau: TableauSport;
  let sante: { mesures: MesureSante[] };
  try {
    [tableau, sante] = await Promise.all([apiJarvis<TableauSport>("sport"), apiJarvis<{ mesures: MesureSante[] }>("sante")]);
  } catch (e) {
    if (e instanceof ApiIndisponible) return <ApiAbsente detail={e.message} />;
    throw e;
  }
  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-5">
      <div>
        <RetourAujourdhui />
      </div>
      <h1 className="text-3xl font-extrabold sm:text-4xl tracking-tight">Santé</h1>
      <SportVue initial={tableau} />
      <SanteMesures mesures={sante.mesures} />
    </div>
  );
}

import ApiAbsente from "@/components/ApiAbsente";
import BilanVue from "@/components/BilanVue";
import { RetourAujourdhui } from "@/components/Liens";
import ResumeSemaine from "@/components/ResumeSemaine";
import TendancesVue from "@/components/TendancesVue";
import { ApiIndisponible, apiJarvis } from "@/lib/api";
import type { Bilan, Tendances } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function PageBilan() {
  let semaine: Bilan;
  let tendances: Tendances;
  try {
    [semaine, tendances] = await Promise.all([apiJarvis<Bilan>("bilan?periode=semaine"), apiJarvis<Tendances>("tendances")]);
  } catch (e) {
    if (e instanceof ApiIndisponible) return <ApiAbsente detail={e.message} />;
    throw e;
  }
  return (
    <div className="mx-auto flex max-w-[96rem] flex-col gap-5">
      <div>
        <RetourAujourdhui />
      </div>
      <h1 className="text-3xl font-extrabold sm:text-4xl tracking-tight">Bilan</h1>
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-phi-inverse">
        <TendancesVue t={tendances} />
        <ResumeSemaine />
      </div>
      <BilanVue initial={semaine} />
    </div>
  );
}

import ApiAbsente from "@/components/ApiAbsente";
import BilanVue from "@/components/BilanVue";
import { RetourAujourdhui } from "@/components/Liens";
import ResumeSemaine from "@/components/ResumeSemaine";
import { ApiIndisponible, apiJarvis } from "@/lib/api";
import type { Bilan } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function PageBilan() {
  let semaine: Bilan;
  try {
    semaine = await apiJarvis<Bilan>("bilan?periode=semaine");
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
      <ResumeSemaine />
      <BilanVue initial={semaine} />
    </div>
  );
}

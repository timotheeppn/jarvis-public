import ApiAbsente from "@/components/ApiAbsente";
import { RetourAujourdhui } from "@/components/Liens";
import MemoireVue from "@/components/MemoireVue";
import { ApiIndisponible, apiJarvis } from "@/lib/api";
import type { EtatMemoire } from "@/lib/types";

export const dynamic = "force-dynamic";

// Ce que Jarvis utilise pour s'adapter : faits, règles, méthodes et documents.
export default async function PageMemoire() {
  let etat: EtatMemoire;
  try {
    etat = await apiJarvis<EtatMemoire>("memoire");
  } catch (e) {
    if (e instanceof ApiIndisponible) return <ApiAbsente detail={e.message} />;
    throw e;
  }
  return (
    <div className="mx-auto flex w-full max-w-7xl flex-col gap-5">
      <div>
        <RetourAujourdhui />
      </div>
      <h1 className="text-3xl font-extrabold sm:text-4xl tracking-tight">Ce que Jarvis sait</h1>
      <MemoireVue initial={etat} />
    </div>
  );
}

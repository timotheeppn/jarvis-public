import ApiAbsente from "@/components/ApiAbsente";
import { RetourAujourdhui } from "@/components/Liens";
import LogsVue from "@/components/LogsVue";
import { ApiIndisponible, apiJarvis } from "@/lib/api";
import type { JournalLogs } from "@/lib/types";

export const dynamic = "force-dynamic";

// Journal des logs (lecture seule) : erreurs, lenteurs, démarrages de l'API, erreurs de l'interface.
export default async function PageLogs() {
  let journal: JournalLogs;
  try {
    journal = await apiJarvis<JournalLogs>("logs");
  } catch (e) {
    if (e instanceof ApiIndisponible) return <ApiAbsente detail={e.message} />;
    throw e;
  }
  return (
    <div className="mx-auto flex w-full max-w-7xl flex-col gap-5">
      <div>
        <RetourAujourdhui />
      </div>
      <h1 className="text-3xl font-extrabold sm:text-4xl tracking-tight">Logs</h1>
      <LogsVue initial={journal} />
    </div>
  );
}

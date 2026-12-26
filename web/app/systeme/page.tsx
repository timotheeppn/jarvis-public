import Link from "next/link";

import ApiAbsente from "@/components/ApiAbsente";
import { RetourAujourdhui } from "@/components/Liens";
import LogsVue from "@/components/LogsVue";
import SystemeVue from "@/components/SystemeVue";
import { ApiIndisponible, apiJarvis } from "@/lib/api";
import type { EtatSysteme, JournalLogs } from "@/lib/types";

export const dynamic = "force-dynamic";

// Deux onglets : l'état de Jarvis (base, sauvegardes, PC) et ses logs (erreurs, lenteurs, démarrages).
export default async function PageSysteme({ searchParams }: { searchParams: Promise<{ vue?: string }> }) {
  const logs = (await searchParams).vue === "logs";
  let contenu: React.ReactNode;
  try {
    contenu = logs ? <LogsVue initial={await apiJarvis<JournalLogs>("logs")} /> : <SystemeVue initial={await apiJarvis<EtatSysteme>("systeme")} />;
  } catch (e) {
    if (e instanceof ApiIndisponible) return <ApiAbsente detail={e.message} />;
    throw e;
  }
  return (
    <div className="mx-auto flex w-full max-w-7xl flex-col gap-5">
      <div>
        <RetourAujourdhui />
      </div>
      <h1 className="text-3xl font-extrabold sm:text-4xl tracking-tight">Système</h1>
      <nav aria-label="Système" className="segment w-fit">
        <Link href="/systeme" aria-current={logs ? undefined : "page"}>
          État
        </Link>
        <Link href="/systeme?vue=logs" aria-current={logs ? "page" : undefined}>
          Logs
        </Link>
      </nav>
      {contenu}
    </div>
  );
}

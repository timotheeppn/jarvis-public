import ApiAbsente from "@/components/ApiAbsente";
import { RetourAujourdhui } from "@/components/Liens";
import FinancesVue from "@/components/FinancesVue";
import { ApiIndisponible, apiJarvis } from "@/lib/api";
import type { EtatBanque, EtatEpargne, TableauBudget } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function PageFinances() {
  let tableau: TableauBudget;
  let epargne: EtatEpargne;
  let banque: EtatBanque;
  try {
    [tableau, epargne, banque] = await Promise.all([apiJarvis<TableauBudget>("finances"), apiJarvis<EtatEpargne>("finances/epargne"), apiJarvis<EtatBanque>("finances/banque")]);
  } catch (e) {
    if (e instanceof ApiIndisponible) return <ApiAbsente detail={e.message} />;
    throw e;
  }
  return (
    <div className="mx-auto flex max-w-[96rem] flex-col gap-5">
      <div>
        <RetourAujourdhui />
      </div>
      <h1 className="text-3xl font-extrabold sm:text-4xl tracking-tight">Finances et projets</h1>
      <FinancesVue initial={tableau} epargne={epargne} banque={banque} />
    </div>
  );
}

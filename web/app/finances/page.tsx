import ApiAbsente from "@/components/ApiAbsente";
import { RetourAujourdhui } from "@/components/Liens";
import FinancesVue from "@/components/FinancesVue";
import { ApiIndisponible, apiJarvis } from "@/lib/api";
import type { EtatBanque, TableauBudget } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function PageFinances() {
  let tableau: TableauBudget;
  let banque: EtatBanque;
  try {
    [tableau, banque] = await Promise.all([apiJarvis<TableauBudget>("finances"), apiJarvis<EtatBanque>("finances/banque")]);
  } catch (e) {
    if (e instanceof ApiIndisponible) return <ApiAbsente detail={e.message} />;
    throw e;
  }
  return (
    <div className="mx-auto flex max-w-[96rem] flex-col gap-5">
      <div>
        <RetourAujourdhui />
      </div>
      <h1 className="text-3xl font-extrabold sm:text-4xl tracking-tight">Finances et budget</h1>
      <FinancesVue initial={tableau} banque={banque} />
    </div>
  );
}

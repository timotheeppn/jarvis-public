import ApiAbsente from "@/components/ApiAbsente";
import { RetourAujourdhui } from "@/components/Liens";
import ProjetsVue from "@/components/ProjetsVue";
import { ApiIndisponible, apiJarvis } from "@/lib/api";
import type { ListeObjectifs, TableauProjets } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function PageProjetPerso() {
  let tableau: TableauProjets;
  let liste: ListeObjectifs;
  try {
    [tableau, liste] = await Promise.all([apiJarvis<TableauProjets>("projets"), apiJarvis<ListeObjectifs>("objectifs")]);
  } catch (e) {
    if (e instanceof ApiIndisponible) return <ApiAbsente detail={e.message} />;
    throw e;
  }
  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-5">
      <div>
        <RetourAujourdhui />
      </div>
      <h1 className="text-3xl font-extrabold sm:text-4xl tracking-tight">Projet perso</h1>
      <ProjetsVue initial={tableau} objectifs={liste.objectifs.filter((o) => o.statut === "actif")} />
    </div>
  );
}

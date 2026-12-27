import AjoutConcentration from "@/components/AjoutConcentration";
import ApiAbsente from "@/components/ApiAbsente";
import ChronoVue from "@/components/ChronoVue";
import HistoriqueConcentration from "@/components/HistoriqueConcentration";
import { RetourAujourdhui } from "@/components/Liens";
import { ApiIndisponible, apiJarvis } from "@/lib/api";
import { instantDe } from "@/lib/ecran";
import type { CourbeConcentration, ListeObjectifs, ReponseMinuteur } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function PageConcentration() {
  let etat: ReponseMinuteur;
  let liste: ListeObjectifs;
  let courbe: CourbeConcentration;
  try {
    // « minuteur » renvoie aussi l'état du chrono (et fait avancer les phases échues).
    [etat, liste, courbe] = await Promise.all([
      apiJarvis<ReponseMinuteur>("minuteur"),
      apiJarvis<ListeObjectifs>("objectifs"),
      apiJarvis<CourbeConcentration>("concentration/courbe?jours=30"),
    ]);
  } catch (e) {
    if (e instanceof ApiIndisponible) return <ApiAbsente detail={e.message} />;
    throw e;
  }
  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-5">
      <div>
        <RetourAujourdhui />
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-3xl font-extrabold sm:text-4xl tracking-tight">Concentration</h1>
        <AjoutConcentration dateDefaut={instantDe(new Date()).jour} />
      </div>
      {/* Chrono et jour choisi côte à côte (grand écran), courbe sur toute la largeur en dessous */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-phi">
        <ChronoVue initial={etat} domaines={liste.domaines} objectifs={liste.objectifs.filter((o) => o.statut === "actif")} />
        <HistoriqueConcentration courbe={courbe} initial={etat.concentration} domaines={liste.domaines} />
      </div>
    </div>
  );
}

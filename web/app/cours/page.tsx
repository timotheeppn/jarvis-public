import ApiAbsente from "@/components/ApiAbsente";
import { RetourAujourdhui } from "@/components/Liens";
import CoursVue from "@/components/CoursVue";
import GalaxieVue from "@/components/GalaxieVue";
import { ApiIndisponible, apiJarvis } from "@/lib/api";
import type {
  FicheSavoir,
  FichierSavoir,
  Galaxie,
  TableauSavoirs,
} from "@/lib/types";
import Link from "next/link";

export const dynamic = "force-dynamic";

type Params = {
  racine?: string;
  dossier?: string;
  fichier?: string;
  q?: string;
  vue?: string;
};

/** Bascule Dossiers | Galaxie : deux liens, pour que le retour du navigateur ramène à la vue d'avant. */
function Vues({ galaxie }: { galaxie: boolean }) {
  const lien = (actif: boolean) =>
    `puce flex items-center !text-sm ${actif ? "!border-[var(--accent)] font-bold" : "texte-doux"}`;
  return (
    <nav aria-label="Vue" className="flex gap-2">
      <Link
        href="/cours"
        aria-current={galaxie ? undefined : "page"}
        className={lien(!galaxie)}
      >
        Dossiers
      </Link>
      <Link
        href="/cours?vue=galaxie"
        aria-current={galaxie ? "page" : undefined}
        className={lien(galaxie)}
      >
        Galaxie
      </Link>
    </nav>
  );
}

/**
 * Cours (index des savoirs) : l'adresse dit tout (`?racine=0&dossier=UTC/GI03`, `?fichier=12`, `?q=intégrale`),
 * pour que le bouton retour et les liens partagés marchent. Un fichier ouvert montre aussi son
 * dossier ; une fiche introuvable (fichier déplacé) laisse simplement le dossier affiché.
 */
export default async function PageCours({
  searchParams,
}: {
  searchParams: Promise<Params>;
}) {
  const p = await searchParams;
  const q = (p.q ?? "").trim().slice(0, 200);
  const enGalaxie = p.vue === "galaxie";
  let galaxie: Galaxie | null = null;
  let tableau: TableauSavoirs;
  let fiche: FicheSavoir | null = null;
  let resultats: FichierSavoir[] | null = null;
  try {
    if (enGalaxie) galaxie = await apiJarvis<Galaxie>("savoirs/galaxie");
    if (p.fichier && /^\d+$/.test(p.fichier)) {
      fiche = await apiJarvis<FicheSavoir>(
        `savoirs/fichiers/${p.fichier}`,
      ).catch(() => null);
    }
    const racine = fiche ? String(fiche.racine) : p.racine;
    const dossier = fiche ? fiche.dossier : (p.dossier ?? "");
    const params =
      racine && /^\d+$/.test(racine)
        ? `?racine=${racine}&dossier=${encodeURIComponent(dossier)}`
        : "";
    tableau = await apiJarvis<TableauSavoirs>(`savoirs${params}`).catch(() =>
      apiJarvis<TableauSavoirs>("savoirs"),
    );
    if (q)
      resultats = (
        await apiJarvis<{ resultats: FichierSavoir[] }>(
          `savoirs/recherche?q=${encodeURIComponent(q)}`,
        )
      ).resultats;
  } catch (e) {
    if (e instanceof ApiIndisponible) return <ApiAbsente detail={e.message} />;
    throw e;
  }
  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-5">
      <div>
        <RetourAujourdhui />
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">
          Cours
        </h1>
        {tableau.etat.racines.length > 0 && <Vues galaxie={enGalaxie} />}
      </div>
      {galaxie && tableau.etat.racines.length > 0 ? (
        <GalaxieVue galaxie={galaxie} />
      ) : (
        <CoursVue tableau={tableau} fiche={fiche} q={q} resultats={resultats} />
      )}
    </div>
  );
}

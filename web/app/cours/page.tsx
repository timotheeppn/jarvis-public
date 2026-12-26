import ApiAbsente from "@/components/ApiAbsente";
import { RetourAujourdhui } from "@/components/Liens";
import CoursVue from "@/components/CoursVue";
import EchangesVue from "@/components/EchangesVue";
import GalaxieVue from "@/components/GalaxieVue";
import { ApiIndisponible, apiJarvis } from "@/lib/api";
import type {
  FicheSavoir,
  FichierSavoir,
  Galaxie,
  TableauEchanges,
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

type Vue = "dossiers" | "galaxie" | "pochettes";

/** Bascule Dossiers | Galaxie | Pochettes : des liens, pour que le retour du navigateur ramène à la vue d'avant. */
function Vues({ vue }: { vue: Vue }) {
  const lien = (actif: boolean) =>
    `puce flex items-center !text-sm ${actif ? "!border-[var(--accent)] font-bold" : "texte-doux"}`;
  const vues: [Vue, string, string][] = [
    ["dossiers", "/cours", "Dossiers"],
    ["galaxie", "/cours?vue=galaxie", "Galaxie"],
    ["pochettes", "/cours?vue=pochettes", "Pochettes"],
  ];
  return (
    <nav aria-label="Vue" className="flex flex-wrap gap-2">
      {vues.map(([v, href, nom]) => (
        <Link key={v} href={href} aria-current={vue === v ? "page" : undefined} className={lien(vue === v)}>
          {nom}
        </Link>
      ))}
    </nav>
  );
}

/**
 * Base de connaissance (index des savoirs, route /cours) : l'adresse dit tout (`?racine=0&dossier=UTC/GI03`,
 * `?fichier=12`, `?q=intégrale`, `?vue=galaxie`, `?vue=pochettes` pour les pochettes de révision),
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
  const vue: Vue = p.vue === "galaxie" || p.vue === "pochettes" ? p.vue : "dossiers";
  let galaxie: Galaxie | null = null;
  let echanges: TableauEchanges | null = null;
  let tableau: TableauSavoirs;
  let fiche: FicheSavoir | null = null;
  let resultats: FichierSavoir[] | null = null;
  try {
    if (vue === "galaxie") galaxie = await apiJarvis<Galaxie>("savoirs/galaxie");
    if (vue === "pochettes") echanges = await apiJarvis<TableauEchanges>("echanges");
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
          Base de connaissance
        </h1>
        <Vues vue={vue} />
      </div>
      {echanges ? (
        <EchangesVue initial={echanges} />
      ) : galaxie && tableau.etat.racines.length > 0 ? (
        <GalaxieVue galaxie={galaxie} />
      ) : (
        <CoursVue tableau={tableau} fiche={fiche} q={q} resultats={resultats} />
      )}
    </div>
  );
}

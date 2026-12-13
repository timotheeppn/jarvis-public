"use client";

import { ChevronRight, Download, ExternalLink, File, FileCode, FileText, Folder, Image as IconeImage, Presentation, RefreshCw, Search, Sheet, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { appel, envoyer, ErreurApi } from "@/lib/client";
import type { EtatSavoirs, FicheSavoir, FichierSavoir, GenreSavoir, TableauSavoirs } from "@/lib/types";

const ICONES: Record<GenreSavoir, LucideIcon> = {
  pdf: FileText,
  image: IconeImage,
  code: FileCode,
  texte: FileText,
  document: FileText,
  presentation: Presentation,
  tableur: Sheet,
  autre: File,
};

const hrefDossier = (racine: number, dossier: string) => `/cours?racine=${racine}${dossier ? `&dossier=${encodeURIComponent(dossier)}` : ""}`;
const hrefFichier = (id: number) => `/cours?fichier=${id}`;
const contenu = (id: number, telecharger = false) => `/api/jarvis/savoirs/fichiers/${id}/contenu${telecharger ? "?telecharger=1" : ""}`;

function taille(o: number) {
  if (o < 1024) return `${o} o`;
  if (o < 1024 * 1024) return `${Math.round(o / 1024)} Ko`;
  return `${(o / 1024 / 1024).toFixed(1).replace(".", ",")} Mo`;
}

const dateCourte = (iso: string) => new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(`${iso.slice(0, 10)}T00:00:00Z`));

/** Extrait de recherche : les mots trouvés (entre \u0002 et \u0003) sont surlignés. */
function Extrait({ texte }: { texte: string }) {
  const morceaux = texte.split(/(\u0002[^\u0003]*\u0003)/);
  return (
    <span className="texte-doux line-clamp-2 text-xs">
      {morceaux.map((m, i) =>
        m.startsWith("\u0002") ? (
          <mark key={i} className="rounded bg-[var(--accent)]/25 px-0.5 text-[var(--texte)]">
            {m.slice(1, -1)}
          </mark>
        ) : (
          m
        ),
      )}
    </span>
  );
}

function LigneFichier({ f, actif, chemin }: { f: FichierSavoir; actif?: boolean; chemin?: boolean }) {
  const Icone = ICONES[f.genre] ?? File;
  const lieu = [f.matiere, f.periode].filter(Boolean).join(" · ");
  return (
    <li>
      <Link
        href={hrefFichier(f.id)}
        aria-current={actif ? "true" : undefined}
        className={`flex min-h-11 items-center gap-3 rounded-xl px-3 py-2 text-sm transition-colors hover:bg-[var(--verre-fort)] ${actif ? "bg-[var(--verre-fort)]" : ""}`}
      >
        <Icone aria-hidden size={18} className="texte-doux shrink-0" />
        <span className="flex min-w-0 flex-1 flex-col">
          <span className="truncate font-semibold">{f.nom}</span>
          {chemin && <span className="texte-doux truncate text-xs">{f.dossier || "(racine)"}</span>}
          {f.extrait && <Extrait texte={f.extrait} />}
        </span>
        <span className="texte-doux shrink-0 text-xs tabular-nums">{chemin && lieu ? lieu : taille(f.taille)}</span>
      </Link>
    </li>
  );
}

function Relies({ titre, liste, vide }: { titre: string; liste: FichierSavoir[]; vide: string }) {
  return (
    <div className="flex flex-col gap-1">
      <h3 className="texte-doux text-xs font-bold tracking-widest uppercase">{titre}</h3>
      {liste.length === 0 ? (
        <p className="texte-doux text-sm">{vide}</p>
      ) : (
        <ul className="flex flex-col" aria-label={titre}>
          {liste.map((f) => (
            <LigneFichier key={f.id} f={f} chemin />
          ))}
        </ul>
      )}
    </div>
  );
}

/** Fiche d'un fichier : ouvrir, télécharger, aperçu (PDF, image ou texte) et fichiers reliés. */
function Fiche({ f }: { f: FicheSavoir }) {
  const Icone = ICONES[f.genre] ?? File;
  const infos = [f.matiere, f.periode, taille(f.taille), `modifié le ${dateCourte(f.modifie_le)}`].filter(Boolean).join(" · ");
  return (
    <section aria-labelledby="titre-fiche" className="verre bloc flex min-w-0 flex-col gap-4 p-5">
      <div className="flex items-start gap-3">
        <Icone aria-hidden size={24} className="mt-1 shrink-0 text-[var(--accent)]" />
        <div className="min-w-0">
          <h2 id="titre-fiche" className="text-xl font-extrabold break-words">
            {f.nom}
          </h2>
          <p className="texte-doux text-sm">{infos}</p>
        </div>
      </div>
      <div className="flex flex-wrap gap-2">
        {f.ouvrable && (
          <a href={contenu(f.id)} target="_blank" rel="noopener noreferrer" className="bouton bouton-principal flex items-center gap-2">
            <ExternalLink aria-hidden size={16} /> Ouvrir
          </a>
        )}
        <a href={contenu(f.id, true)} className="bouton flex items-center gap-2">
          <Download aria-hidden size={16} /> Télécharger
        </a>
      </div>

      {f.genre === "pdf" && <iframe title={`Aperçu de ${f.nom}`} src={contenu(f.id)} className="h-[60vh] w-full rounded-xl border border-[var(--bord-verre)] bg-white" />}
      {f.genre === "image" && f.ouvrable && (
        <img src={contenu(f.id)} alt={f.nom} className="max-h-[60vh] w-full rounded-xl object-contain" />
      )}
      {f.genre !== "pdf" && f.apercu && <pre className="max-h-[50vh] overflow-auto rounded-xl bg-[var(--verre)] p-3 text-xs whitespace-pre-wrap break-words">{f.apercu}</pre>}
      {f.genre === "pdf" && !f.apercu && <p className="texte-doux text-xs">Texte de ce PDF non lu (scanné, protégé ou trop gros) : la recherche ne trouve que son nom.</p>}

      <div className="flex flex-col gap-4">
        <h2 className="text-xs font-bold tracking-widest uppercase">Reliés</h2>
        <Relies titre="Même matière, ailleurs" liste={f.relies.matiere} vide={f.matiere ? "Rien d'autre dans cette matière." : "Matière inconnue (fichier hors d'un dossier de matière)."} />
        <Relies titre={`Même sujet${f.relies.mots_cles.length ? ` (${f.relies.mots_cles.slice(0, 4).join(", ")})` : ""}`} liste={f.relies.sujet} vide="Aucun autre fichier ne parle de ces mots." />
        <Relies titre="Même dossier" liste={f.relies.dossier} vide="Seul fichier de son dossier." />
      </div>
    </section>
  );
}

/** État de l'index : dossiers réglés, dernière actualisation, bouton « Actualiser » (suivi toutes les 3 s). */
function Index({ initial }: { initial: EtatSavoirs }) {
  const router = useRouter();
  const [etat, setEtat] = useState(initial);
  const [erreur, setErreur] = useState<string | null>(null);

  useEffect(() => setEtat(initial), [initial]);
  useEffect(() => {
    if (!etat.en_cours) return;
    const minuterie = setInterval(async () => {
      try {
        const t = await appel<TableauSavoirs>("savoirs");
        setEtat(t.etat);
        if (!t.etat.en_cours) router.refresh();
      } catch {
        /* nouvel essai dans 3 s */
      }
    }, 3000);
    return () => clearInterval(minuterie);
  }, [etat.en_cours, router]);

  async function actualiser() {
    setErreur(null);
    try {
      setEtat(await envoyer<EtatSavoirs>("savoirs/actualiser", "POST"));
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : "Erreur inattendue.");
    }
  }

  const derniere = etat.racines.map((r) => r.parcouru_le).filter(Boolean).sort()[0];
  return (
    <section aria-label="Index des fichiers" className="flex flex-wrap items-center gap-3 text-sm">
      <p className="texte-doux min-w-0 flex-1 basis-60" aria-live="polite">
        {etat.en_cours
          ? `Lecture des fichiers… ${etat.traites} lu${etat.traites > 1 ? "s" : ""}`
          : `${etat.total} fichier${etat.total > 1 ? "s" : ""}${derniere ? ` · à jour du ${dateCourte(derniere)} à ${derniere.slice(11, 16)}` : " · jamais lus"}`}
        {etat.racines.some((r) => !r.present) && ` · débranché : ${etat.racines.filter((r) => !r.present).map((r) => r.nom).join(", ")}`}
        {!etat.lecture_pdf && " · texte des PDF non lu (installer poppler-utils)"}
      </p>
      <button type="button" className="bouton compact flex items-center gap-2" onClick={actualiser} disabled={etat.en_cours}>
        <RefreshCw aria-hidden size={16} className={etat.en_cours ? "animate-spin" : undefined} /> Actualiser
      </button>
      {erreur && (
        <p role="alert" className="w-full" style={{ color: "var(--alerte)" }}>
          {erreur}
        </p>
      )}
    </section>
  );
}

export default function CoursVue({ tableau, fiche, q, resultats }: { tableau: TableauSavoirs; fiche: FicheSavoir | null; q: string; resultats: FichierSavoir[] | null }) {
  const t = tableau;
  if (t.etat.racines.length === 0) {
    return (
      <section className="verre bloc flex flex-col gap-2 p-5 text-sm">
        <h2 className="text-lg font-extrabold">Aucun dossier à lire</h2>
        <p>
          Indique tes dossiers de cours dans <code>~/.config/jarvis/secrets.env</code>, séparés par « : », puis relance Jarvis :
        </p>
        <pre className="overflow-x-auto rounded-xl bg-[var(--verre)] p-3 text-xs">JARVIS_SAVOIRS_DOSSIERS=~/Cours:/mnt/disque/Ecole</pre>
        <p className="texte-doux">Jarvis les lit seulement : il n&apos;y écrit, ne déplace et ne supprime jamais rien.</p>
      </section>
    );
  }

  const liste = (
    <div className="flex min-w-0 flex-col gap-4">
      <form action="/cours" role="search" className="flex gap-2">
        <label htmlFor="recherche-savoirs" className="sr-only">
          Chercher dans tes fichiers
        </label>
        <input id="recherche-savoirs" name="q" type="search" defaultValue={q} maxLength={200} placeholder="Chercher : intégrale, Rigidbody, TD 3…" className="champ min-w-0 flex-1" />
        <button type="submit" className="bouton bouton-principal grid shrink-0 place-items-center !px-3" aria-label="Chercher">
          <Search aria-hidden size={18} />
        </button>
      </form>
      <Index initial={t.etat} />

      {resultats !== null ? (
        <section aria-labelledby="titre-resultats" className="verre bloc flex flex-col gap-2 p-4">
          <div className="flex items-center justify-between gap-2">
            <h2 id="titre-resultats" className="text-xs font-bold tracking-widest uppercase texte-doux">
              {resultats.length ? `${resultats.length}${resultats.length === 40 ? "+" : ""} résultat${resultats.length > 1 ? "s" : ""} pour « ${q} »` : `Rien pour « ${q} »`}
            </h2>
            <Link href={t.racine === null ? "/cours" : hrefDossier(t.racine, t.dossier)} className="bouton compact shrink-0 text-sm">
              Effacer
            </Link>
          </div>
          <ul className="flex flex-col" aria-label="Résultats">
            {resultats.map((f) => (
              <LigneFichier key={f.id} f={f} actif={f.id === fiche?.id} chemin />
            ))}
          </ul>
        </section>
      ) : (
        <section aria-label="Dossier" className="verre bloc flex flex-col gap-2 p-4">
          {t.fil.length > 0 && (
            <nav aria-label="Fil d'Ariane" className="flex flex-wrap items-center gap-x-1 text-sm">
              <Link href="/cours" className="texte-doux flex min-h-11 items-center px-1 hover:underline">
                Tout
              </Link>
              {t.fil.map((e, i) => (
                <span key={e.dossier} className="flex items-center gap-1">
                  <ChevronRight aria-hidden size={14} className="texte-doux" />
                  {i === t.fil.length - 1 ? (
                    <span aria-current="page" className="flex min-h-11 items-center px-1 font-bold">
                      {e.nom}
                    </span>
                  ) : (
                    <Link href={hrefDossier(t.racine!, e.dossier)} className="flex min-h-11 items-center px-1 hover:underline">
                      {e.nom}
                    </Link>
                  )}
                </span>
              ))}
            </nav>
          )}
          {t.dossiers.length === 0 && t.fichiers.length === 0 && <p className="texte-doux p-2 text-sm">{t.etat.en_cours ? "Lecture en cours…" : "Dossier vide. Appuie sur « Actualiser » si tu viens d'ajouter des fichiers."}</p>}
          {t.dossiers.length > 0 && (
            <ul className="flex flex-col" aria-label="Dossiers">
              {t.dossiers.map((d) => (
                <li key={`${d.racine}-${d.dossier}`}>
                  <Link href={hrefDossier(d.racine, d.dossier)} className="flex min-h-11 items-center gap-3 rounded-xl px-3 py-2 text-sm font-semibold transition-colors hover:bg-[var(--verre-fort)]">
                    <Folder aria-hidden size={18} className="shrink-0 text-[var(--accent)]" />
                    <span className="min-w-0 flex-1 truncate">{d.nom}</span>
                    {d.nb > 0 && <span className="texte-doux text-xs font-normal tabular-nums">{d.nb}</span>}
                  </Link>
                </li>
              ))}
            </ul>
          )}
          {t.fichiers.length > 0 && (
            <ul className="flex flex-col" aria-label="Fichiers">
              {t.fichiers.map((f) => (
                <LigneFichier key={f.id} f={f} actif={f.id === fiche?.id} />
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  );

  return (
    <div className={`grid grid-cols-1 gap-5 ${fiche ? "lg:grid-cols-[minmax(0,1fr)_minmax(0,1.618fr)]" : ""}`}>
      {fiche && (
        <div className="min-w-0 lg:order-2">
          <Fiche f={fiche} />
        </div>
      )}
      <div className="min-w-0 lg:order-1">{liste}</div>
    </div>
  );
}

import { RetourAujourdhui } from "@/components/Liens";
import PersonnalisationVue from "@/components/PersonnalisationVue";

/** Personnalisation : visuel de l'accueil, mode clair ou sombre et couleurs, gardés dans ce navigateur. */
export default function PagePersonnalisation() {
  return (
    <div className="mx-auto flex max-w-7xl flex-col gap-5">
      <div>
        <RetourAujourdhui />
      </div>
      <h1 className="text-3xl font-extrabold sm:text-4xl tracking-tight">Personnalisation</h1>
      <p className="texte-doux text-sm">Chaque appareil garde ses propres choix. Aussi par Ctrl+K : « Thème clair », « Accueil tableau de bord »…</p>
      <PersonnalisationVue />
    </div>
  );
}

import Galaxie from "@/components/Galaxie";

/**
 * Élément central : la nébuleuse flotte seule, sans cercle ni graduations autour (épuré, façon
 * espace). L'avancement de la journée reste écrit dans la carte « Remplir ma journée ».
 */
export default function Reacteur({ ips }: { ips?: number }) {
  return (
    <div className="reacteur relative aspect-square w-full" aria-hidden>
      {/* Disque sous la brume : invisible en sombre, il donne un fond net à la brume en clair */}
      <div className="absolute inset-[8%] rounded-full" style={{ background: "var(--reacteur-disque)", boxShadow: "var(--reacteur-ombre)" }} />
      {/* La brume déborde (elle « respire » dans l'espace central) sans jamais capter les clics */}
      <Galaxie ips={ips} className="pointer-events-none absolute -inset-[18%] !h-[136%] !w-[136%]" />
    </div>
  );
}

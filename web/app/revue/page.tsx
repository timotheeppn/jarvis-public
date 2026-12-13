import { RetourAujourdhui } from "@/components/Liens";
import RevueVue from "@/components/RevueVue";
import SemaineMethode from "@/components/SemaineMethode";

export const metadata = { title: "Jarvis · revue du dimanche" };

export default function PageRevue() {
  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-5">
      <div>
        <RetourAujourdhui />
      </div>
      <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">Revue du dimanche</h1>
      {/* La semaine en cours (mode, compteurs, priorités), puis la revue pas à pas */}
      <SemaineMethode />
      <RevueVue />
    </div>
  );
}

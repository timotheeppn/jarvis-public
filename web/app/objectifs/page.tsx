import ApiAbsente from "@/components/ApiAbsente";
import { RetourAujourdhui } from "@/components/Liens";
import ObjectifsVue from "@/components/ObjectifsVue";
import { ApiIndisponible, apiJarvis } from "@/lib/api";
import type { EtatNote } from "@/lib/cerveau";
import type { ListeObjectifs } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function PageObjectifs() {
  let liste: ListeObjectifs;
  let note: EtatNote;
  try {
    [liste, note] = await Promise.all([apiJarvis<ListeObjectifs>("objectifs"), apiJarvis<EtatNote>("cerveau/notes/aujourdhui")]);
  } catch (e) {
    if (e instanceof ApiIndisponible) return <ApiAbsente detail={e.message} />;
    throw e;
  }
  return (
    <div className="mx-auto flex max-w-[100rem] flex-col gap-5">
      <div>
        <RetourAujourdhui />
      </div>
      <h1 className="text-3xl font-extrabold sm:text-4xl tracking-tight">Objectifs</h1>
      <ObjectifsVue initial={liste} note={note} />
    </div>
  );
}

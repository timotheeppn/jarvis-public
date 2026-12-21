import { redirect } from "next/navigation";

// Les pochettes de révision sont une vue de la Base de connaissance : l'ancienne adresse y mène.
export default function PageEchanges() {
  redirect("/cours?vue=pochettes");
}

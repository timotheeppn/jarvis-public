import { redirect } from "next/navigation";

// Ancienne adresse : les logs sont un onglet de Système.
export default function PageLogs() {
  redirect("/systeme?vue=logs");
}

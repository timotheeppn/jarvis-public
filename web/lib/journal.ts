import "server-only";

import { appendFile, mkdir } from "node:fs/promises";
import { homedir } from "node:os";
import { dirname, join } from "node:path";

/**
 * Écrit une ligne dans le journal des logs de Jarvis (le même fichier que l'API Python,
 * `~/.local/state/jarvis/jarvis.log` ou `JARVIS_LOG_FILE`), au même format :
 * `AAAA-MM-JJ HH:MM:SS NIVEAU source : message`. La rotation est faite par l'API.
 * Ne jamais y mettre de données saisies par Tim. Un échec d'écriture est ignoré : le
 * journal ne doit jamais casser une page.
 */
const fichier = () =>
  process.env.JARVIS_LOG_FILE ?? join(process.env.XDG_STATE_HOME ?? join(homedir(), ".local", "state"), "jarvis", "jarvis.log");

const deux = (n: number) => String(n).padStart(2, "0");
const horodatage = (d = new Date()) =>
  `${d.getFullYear()}-${deux(d.getMonth() + 1)}-${deux(d.getDate())} ${deux(d.getHours())}:${deux(d.getMinutes())}:${deux(d.getSeconds())}`;

export async function noter(niveau: "ERROR" | "WARNING" | "INFO", source: string, message: string) {
  try {
    const f = fichier();
    await mkdir(dirname(f), { recursive: true });
    await appendFile(f, `${horodatage()} ${niveau} jarvis.${source} : ${message.replace(/\s+/g, " ")}\n`, "utf-8");
  } catch {
    // journal indisponible : on n'empêche pas la page de s'afficher
  }
}

"use client";

import { useEffect, useState } from "react";

import { appel } from "@/lib/client";
import type { MeteoVille } from "@/lib/types";

/**
 * Météo du jour, une ligne par ville (réglage METEO_VILLES). Lue après l'affichage de l'accueil,
 * pour ne jamais le retarder ; sans réglage ou sans réseau, rien ne s'affiche.
 */
export default function Meteo() {
  const [villes, setVilles] = useState<MeteoVille[]>([]);
  useEffect(() => {
    let present = true;
    appel<{ villes: MeteoVille[] }>("meteo")
      .then((r) => present && setVilles(r.villes))
      .catch(() => undefined); // la météo est un plus : son absence n'est pas une erreur à montrer
    return () => {
      present = false;
    };
  }, []);
  if (villes.length === 0) return null;
  return (
    <ul aria-label="Météo du jour" className="flex min-w-0 flex-1 flex-col items-end text-xs leading-snug">
      {villes.map(({ ville, jours: [j] }) => (
        <li key={ville} className="flex max-w-full gap-1.5">
          <span className="texte-doux truncate">{ville}</span>
          <span className="flex-none font-semibold">
            {j.min}/{j.max} °C
          </span>
          <span className="flex-none">
            {j.ciel}
            {j.pluie_pct !== null && j.pluie_pct >= 30 && ` ${j.pluie_pct} %`}
          </span>
        </li>
      ))}
    </ul>
  );
}

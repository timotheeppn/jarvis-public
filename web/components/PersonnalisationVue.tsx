"use client";

import { useEffect, useState } from "react";

import { ACCUEILS, accueilActuel, choisirAccueil, type Accueil } from "@/lib/accueil";
import { appliquerMode, appliquerTheme, modeActuel, MODES, themeActuel, THEMES, type Mode, type Theme } from "@/lib/theme";

/** Un choix en boutons radio (flèches gérées par le navigateur entre les options). */
function Choix<T extends string>({
  titre,
  nom,
  options,
  valeur,
  choisir,
}: {
  titre: string;
  nom: string;
  options: { cle: T; nom: string }[];
  valeur: T;
  choisir: (v: T) => void;
}) {
  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="mb-1 font-semibold">{titre}</legend>
      {options.map((o) => (
        <label key={o.cle} className="flex items-center gap-2">
          <input
            type="radio"
            name={nom}
            className="h-4 w-4 accent-[var(--accent)]"
            checked={valeur === o.cle}
            onChange={() => choisir(o.cle)}
          />
          {o.nom}
        </label>
      ))}
    </fieldset>
  );
}

/** Les trois réglages, indépendants : visuel de l'accueil, mode (automatique, clair, sombre), couleurs. */
export default function PersonnalisationVue() {
  const [theme, setTheme] = useState<Theme>("lavande");
  const [mode, setMode] = useState<Mode>("clair");
  const [accueil, setAccueil] = useState<Accueil>("jarvis");
  useEffect(() => {
    setTheme(themeActuel());
    setMode(modeActuel());
    setAccueil(accueilActuel());
  }, []);
  return (
    <div className="verre bloc flex flex-col gap-6 p-5 sm:flex-row sm:gap-12">
      <Choix
        titre="Accueil"
        nom="accueil"
        options={ACCUEILS}
        valeur={accueil}
        choisir={(a) => {
          choisirAccueil(a);
          setAccueil(a);
        }}
      />
      <Choix
        titre="Mode"
        nom="mode"
        options={MODES}
        valeur={mode}
        choisir={(m) => {
          appliquerMode(m);
          setMode(m);
        }}
      />
      <Choix
        titre="Couleurs"
        nom="theme"
        options={THEMES}
        valeur={theme}
        choisir={(t) => {
          appliquerTheme(t);
          setTheme(t);
        }}
      />
    </div>
  );
}

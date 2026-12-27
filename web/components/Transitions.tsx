"use client";

import { usePathname, useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useRef, type ReactNode } from "react";

import { CLE_VUE } from "@/components/DeuxVues";
import { TELEPHONE, vueDe } from "@/lib/accueil";
import { PAGES } from "@/lib/pages";

// Navigation entre les pages de Jarvis, sans animation (retirée à la demande de Tim, 27/12/2026).
type Outils = {
  naviguer: (href: string) => void;
  revenir: () => void;
  accueil: () => void;
};

const Contexte = createContext<Outils>({ naviguer: () => {}, revenir: () => {}, accueil: () => {} });
export const useTransitions = () => useContext(Contexte);

/** Dernière page de départ (« / » ou « /menu »), notée par la barre d'onglets : le bouton « Menu » du téléphone y ramène. */
export const CLE_ORIGINE = "jarvis:origine";

/** Page ouverte depuis l'accueil et vue où on l'a ouverte (« /journal 1 ») : le bouton « Menu » y ramène. */
const CLE_DEPART = "jarvis:depart";

// Nombre de pages ouvertes dans Jarvis (le temps de l'onglet) : à zéro, « retour » mène à l'accueil.
const CLE_PROFONDEUR = "jarvis:profondeur";
const lireProfondeur = () => {
  try {
    return Number(sessionStorage.getItem(CLE_PROFONDEUR)) || 0;
  } catch {
    return 0;
  }
};
const ecrireProfondeur = (n: number) => {
  try {
    sessionStorage.setItem(CLE_PROFONDEUR, String(Math.max(0, n)));
  } catch {
    /* stockage indisponible : « retour » mène à l'accueil */
  }
};

/**
 * Fournit `naviguer`, `revenir` (page précédente) et `accueil` (Aujourd'hui) à toute l'application.
 * Le retour (Ctrl+Z, Alt+←, bouton du navigateur) suit l'historique ; sans historique dans Jarvis,
 * il ramène à Aujourd'hui.
 */
export default function Transitions({ children }: { children: ReactNode }) {
  const router = useRouter();
  const chemin = usePathname();
  const retourEnCours = useRef(false);
  const cheminAffiche = useRef(chemin);

  // Page hydratée (les effets de la racine passent après ceux de toute la page) : les tests
  // attendent ce marqueur avant de taper, sinon une saisie trop rapide est perdue.
  useEffect(() => {
    document.documentElement.dataset.pret = "1";
  }, []);

  // Page ouverte depuis l'accueil : on retient la vue d'où elle vient.
  useEffect(() => {
    if (cheminAffiche.current === "/" && chemin !== "/")
      try {
        sessionStorage.setItem(CLE_DEPART, `${chemin} ${sessionStorage.getItem(CLE_VUE) === "2" ? "2" : "1"}`);
      } catch {
        /* stockage indisponible : le bouton « Menu » choisit la vue selon la page */
      }
    cheminAffiche.current = chemin;
  }, [chemin]);

  const naviguer = useCallback(
    (href: string) => {
      const cible = href.split(/[?#]/)[0] || "/";
      if (cible !== window.location.pathname) ecrireProfondeur(lireProfondeur() + 1);
      router.push(href);
    },
    [router],
  );

  // Toujours à l'accueil (bouton « Menu »), quelle que soit la page d'où l'on vient :
  // l'historique de Jarvis repart de zéro. On revient sur la vue d'où la page a été ouverte, sinon
  // sur celle où elle a sa carte (`vueDe`). Au téléphone, une page ouverte depuis le menu en cartes y retourne.
  const accueil = useCallback(() => {
    if (window.location.pathname === "/") return;
    ecrireProfondeur(0);
    const page = PAGES.find((p) => `/${p.slug}` === window.location.pathname);
    let cible = "/";
    try {
      const [ouverte, vue] = (sessionStorage.getItem(CLE_DEPART) ?? "").split(" ");
      sessionStorage.setItem(CLE_VUE, ouverte === window.location.pathname ? vue : vueDe(page?.slug ?? ""));
      if (window.matchMedia(TELEPHONE).matches && sessionStorage.getItem(CLE_ORIGINE) === "/menu") cible = "/menu";
    } catch {
      /* stockage indisponible : l'accueil s'ouvre sur Jarvis */
    }
    router.push(cible);
  }, [router]);

  // Retour à la vue précédente.
  const revenir = useCallback(() => {
    const profondeur = lireProfondeur();
    if (profondeur === 0) {
      // Pas d'historique dans Jarvis : on rentre à Aujourd'hui depuis une autre page.
      if (window.location.pathname !== "/") router.push("/");
      return;
    }
    ecrireProfondeur(profondeur - 1);
    retourEnCours.current = true;
    router.back();
  }, [router]);

  useEffect(() => {
    // Ctrl+Z / Cmd+Z hors d'un champ, ou Alt+← : retour. Dans un champ, Ctrl+Z annule la frappe comme d'habitude.
    const clavier = (e: KeyboardEvent) => {
      const ctrlZ = (e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey && e.key.toLowerCase() === "z";
      const altGauche = e.altKey && !e.ctrlKey && !e.metaKey && e.key === "ArrowLeft";
      if (!ctrlZ && !altGauche) return;
      const el = e.target as HTMLElement | null;
      if (el?.closest("input, textarea, select, [contenteditable]:not([contenteditable='false'])")) return;
      e.preventDefault();
      revenir();
    };
    // Bouton « retour » du navigateur : une page de moins (`revenir` l'a déjà comptée).
    const historique = () => {
      if (!retourEnCours.current) ecrireProfondeur(lireProfondeur() - 1);
      retourEnCours.current = false;
    };
    window.addEventListener("keydown", clavier);
    window.addEventListener("popstate", historique);
    return () => {
      window.removeEventListener("keydown", clavier);
      window.removeEventListener("popstate", historique);
    };
  }, [revenir]);

  return <Contexte.Provider value={{ naviguer, revenir, accueil }}>{children}</Contexte.Provider>;
}

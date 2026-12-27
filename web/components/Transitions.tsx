"use client";

import { usePathname, useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useRef, type ReactNode } from "react";

import { CLE_VUE } from "@/components/DeuxVues";
import { TELEPHONE, vueDe } from "@/lib/accueil";
import { PAGES } from "@/lib/pages";

// Animations directionnelles entre les vues, avec l'API native View Transitions (aucune dépendance).
// Sans support (Firefox) ou avec « moins d'animations » : navigation normale, sans effet.
export type Direction = "gauche" | "droite" | "bas" | "haut";

type Outils = {
  naviguer: (href: string, direction?: Direction) => void;
  revenir: () => void;
  accueil: () => void;
};

const Contexte = createContext<Outils>({ naviguer: () => {}, revenir: () => {}, accueil: () => {} });
export const useTransitions = () => useContext(Contexte);

const inverse = (d?: Direction | null): Direction | undefined =>
  d ? ({ gauche: "droite", droite: "gauche", bas: "haut", haut: "bas" } as const)[d] : undefined;

/** Dernière page de départ (« / » ou « /menu »), notée par la barre d'onglets : le bouton « Menu » du téléphone y ramène. */
export const CLE_ORIGINE = "jarvis:origine";

/** Page ouverte depuis l'accueil et vue où on l'a ouverte (« /journal 1 ») : le bouton « Menu » y ramène. */
const CLE_DEPART = "jarvis:depart";

// Sens de chaque navigation, gardé le temps de l'onglet pour rejouer le retour à l'envers.
const CLE = "jarvis:directions";
const lirePile = (): (Direction | null)[] => {
  try {
    return JSON.parse(sessionStorage.getItem(CLE) ?? "[]");
  } catch {
    return [];
  }
};
const ecrirePile = (pile: (Direction | null)[]) => {
  try {
    sessionStorage.setItem(CLE, JSON.stringify(pile.slice(-50)));
  } catch {
    /* stockage indisponible : le retour marche quand même, sans le bon sens */
  }
};

/**
 * Lance `maj` dans une transition de vue orientée.
 * Le sens est posé sur <html data-direction> AVANT `startViewTransition`, car le navigateur
 * capture l'ancienne vue à ce moment-là : poser l'attribut après ferait animer dans le mauvais
 * sens. Sans support ou avec « moins d'animations », `maj` est appelée directement.
 */
function animer(direction: Direction | undefined, maj: () => Promise<void> | void) {
  const racine = document.documentElement;
  const reduit = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!document.startViewTransition || reduit) {
    void maj();
    return;
  }
  // Le sens est posé AVANT la capture de l'ancienne vue, et retiré à la fin.
  if (direction) racine.dataset.direction = direction;
  else delete racine.dataset.direction;
  const t = document.startViewTransition(maj);
  t.finished.finally(() => delete racine.dataset.direction);
}

/**
 * Fournit `naviguer`, `revenir` (page précédente) et `accueil` (Aujourd'hui) à toute l'application.
 * Invariant : chaque navigation animée empile son sens dans `sessionStorage` ; un retour
 * (Ctrl+Z, Alt+←, bouton du navigateur) dépile et rejoue le sens inverse. Si la pile est vide,
 * le retour ramène à Aujourd'hui depuis la colonne d'origine de la page courante.
 */
export default function Transitions({ children }: { children: ReactNode }) {
  const router = useRouter();
  const chemin = usePathname();
  const enAttente = useRef<(() => void) | null>(null);
  const retourEnCours = useRef(false);
  const cheminAffiche = useRef(chemin);

  // Page hydratée (les effets de la racine passent après ceux de toute la page) : les tests
  // attendent ce marqueur avant de taper, sinon une saisie trop rapide est perdue.
  useEffect(() => {
    document.documentElement.dataset.pret = "1";
  }, []);

  // La nouvelle vue est affichée quand le chemin change : on libère la transition.
  useEffect(() => {
    if (cheminAffiche.current === "/" && chemin !== "/")
      try {
        sessionStorage.setItem(CLE_DEPART, `${chemin} ${sessionStorage.getItem(CLE_VUE) === "2" ? "2" : "1"}`);
      } catch {
        /* stockage indisponible : le bouton « Menu » choisit la vue selon la page */
      }
    cheminAffiche.current = chemin;
    enAttente.current?.();
    enAttente.current = null;
  }, [chemin]);

  const attendreChemin = useCallback(
    (action: () => void) =>
      new Promise<void>((fini) => {
        enAttente.current = fini;
        action();
        setTimeout(fini, 2000); // filet de sécurité si la navigation échoue
      }),
    [],
  );

  const naviguer = useCallback(
    (href: string, direction?: Direction) => {
      const cible = href.split(/[?#]/)[0] || "/";
      if (cible === window.location.pathname) {
        router.push(href);
        return;
      }
      ecrirePile([...lirePile(), direction ?? null]);
      animer(direction, () => attendreChemin(() => router.push(href)));
    },
    [router, attendreChemin],
  );

  // Toujours à l'accueil (bouton « ← Menu »), quelle que soit la page d'où l'on vient :
  // l'historique de Jarvis repart de zéro. On revient sur la vue d'où la page a été ouverte, sinon
  // sur celle où elle a sa carte (`vueDe`). Au téléphone, une page ouverte depuis le menu en cartes y retourne.
  const accueil = useCallback(() => {
    if (window.location.pathname === "/") return;
    ecrirePile([]);
    const page = PAGES.find((p) => `/${p.slug}` === window.location.pathname);
    let cible = "/";
    try {
      const [ouverte, vue] = (sessionStorage.getItem(CLE_DEPART) ?? "").split(" ");
      sessionStorage.setItem(CLE_VUE, ouverte === window.location.pathname ? vue : vueDe(page?.slug ?? ""));
      if (window.matchMedia(TELEPHONE).matches && sessionStorage.getItem(CLE_ORIGINE) === "/menu") cible = "/menu";
    } catch {
      /* stockage indisponible : l'accueil s'ouvre sur Jarvis */
    }
    animer(inverse(page?.cote), () => attendreChemin(() => router.push(cible)));
  }, [router, attendreChemin]);

  // Retour à la vue précédente, en glissant dans le sens inverse de l'aller.
  const revenir = useCallback(() => {
    const pile = lirePile();
    if (pile.length === 0) {
      // Pas d'historique dans Jarvis : on rentre à Aujourd'hui depuis une autre page.
      if (window.location.pathname === "/") return;
      const page = PAGES.find((p) => `/${p.slug}` === window.location.pathname);
      animer(inverse(page?.cote), () => attendreChemin(() => router.push("/")));
      return;
    }
    const direction = inverse(pile.pop());
    ecrirePile(pile);
    retourEnCours.current = true;
    animer(direction, () => attendreChemin(() => router.back()));
  }, [router, attendreChemin]);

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
    // Bouton « retour » du navigateur : même animation inversée.
    const historique = () => {
      if (retourEnCours.current) {
        retourEnCours.current = false;
        return;
      }
      const pile = lirePile();
      const direction = inverse(pile.pop());
      ecrirePile(pile);
      // Next peut avoir déjà affiché la page quand la capture a lieu : on n'attend alors pas.
      animer(direction, () =>
        cheminAffiche.current === window.location.pathname ? undefined : attendreChemin(() => {}),
      );
    };
    window.addEventListener("keydown", clavier);
    window.addEventListener("popstate", historique);
    return () => {
      window.removeEventListener("keydown", clavier);
      window.removeEventListener("popstate", historique);
    };
  }, [revenir, attendreChemin]);

  return <Contexte.Provider value={{ naviguer, revenir, accueil }}>{children}</Contexte.Provider>;
}

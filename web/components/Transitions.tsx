"use client";

import { usePathname, useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useRef, type ReactNode } from "react";

import { CLE_VUE } from "@/components/DeuxVues";
import { TELEPHONE, vueDe } from "@/lib/accueil";
import { PAGES } from "@/lib/pages";

// Une page s'ouvre depuis la carte touchée et se referme dans cette carte, avec l'API native View
// Transitions (aucune dépendance). La place de la carte est mesurée à l'écran : l'animation suit
// donc l'appareil et l'accueil choisi. Carte absente de l'écran : simple fondu. Sans support
// (Firefox) ou avec « moins d'animations » : navigation normale, sans effet.
type Outils = {
  naviguer: (href: string, lien?: Element) => void; // `lien` : ce qui a été touché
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

const avecCartes = (chemin: string) => chemin === "/" || chemin === "/menu";

/** Place de la carte à l'écran, en `clip-path` ; `null` si elle n'y est pas. */
function placeDe(lien: Element): string | null {
  const carte = lien.closest(".carte-onglet, .onglet-libre") ?? lien;
  if (carte.closest("[inert]")) return null;
  const r = carte.getBoundingClientRect();
  const [haut, droite, bas, gauche] = [r.top, innerWidth - r.right, innerHeight - r.bottom, r.left].map((v) => Math.max(0, v));
  if (!r.width || !r.height || haut + bas >= innerHeight || gauche + droite >= innerWidth) return null;
  return `inset(${haut}px ${droite}px ${bas}px ${gauche}px round 21px)`;
}

/** La plus grande carte d'une page affichée à l'écran (accueil ou menu), amenée à l'écran s'il défile. */
function placeDeLaPage(chemin: string): string | null {
  const surface = (el: Element) => el.getBoundingClientRect().width * el.getBoundingClientRect().height;
  const liens = [...document.querySelectorAll(`main a[href="${chemin}"], main a[href^="${chemin}?"]`)].filter((el) => surface(el) > 0 && !el.closest("[inert]"));
  const carte = liens.sort((a, b) => surface(b) - surface(a))[0];
  if (carte && !placeDe(carte)) carte.scrollIntoView({ block: "center", behavior: "instant" });
  return carte ? placeDe(carte) : null;
}

/**
 * Lance `maj` dans une transition de vue. `place` : la carte d'où la page s'ouvre. Sans elle, une page
 * quittée (`quittee`) pour l'accueil ou le menu se referme dans sa carte, mesurée une fois la vue affichée.
 */
function animer(maj: () => Promise<void> | void, place: string | null = null, quittee = window.location.pathname) {
  const racine = document.documentElement;
  const reduit = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!document.startViewTransition || reduit) {
    void maj();
    return;
  }
  const poser = (sens: "ouvre" | "ferme", carte: string) => {
    racine.dataset.transition = sens;
    racine.style.setProperty("--carte", carte);
  };
  delete racine.dataset.transition;
  if (place) poser("ouvre", place);
  const t = document.startViewTransition(async () => {
    await maj();
    if (place || avecCartes(quittee) || !avecCartes(window.location.pathname)) return;
    await new Promise((r) => setTimeout(r, 30)); // l'accueil se remet sur sa vue (DeuxVues)
    const retour = placeDeLaPage(quittee);
    if (retour) poser("ferme", retour);
  });
  t.finished.finally(() => {
    delete racine.dataset.transition;
    racine.style.removeProperty("--carte");
  });
}

/**
 * Fournit `naviguer`, `revenir` (page précédente) et `accueil` (Aujourd'hui) à toute l'application.
 * Le retour (Ctrl+Z, Alt+←, bouton du navigateur) suit l'historique ; sans historique dans Jarvis,
 * il ramène à Aujourd'hui.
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
    (href: string, lien?: Element) => {
      const cible = href.split(/[?#]/)[0] || "/";
      if (cible === window.location.pathname) {
        router.push(href);
        return;
      }
      ecrireProfondeur(lireProfondeur() + 1);
      animer(() => attendreChemin(() => router.push(href)), lien ? placeDe(lien) : null);
    },
    [router, attendreChemin],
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
    animer(() => attendreChemin(() => router.push(cible)));
  }, [router, attendreChemin]);

  // Retour à la vue précédente.
  const revenir = useCallback(() => {
    const profondeur = lireProfondeur();
    if (profondeur === 0) {
      // Pas d'historique dans Jarvis : on rentre à Aujourd'hui depuis une autre page.
      if (window.location.pathname !== "/") animer(() => attendreChemin(() => router.push("/")));
      return;
    }
    ecrireProfondeur(profondeur - 1);
    retourEnCours.current = true;
    animer(() => attendreChemin(() => router.back()));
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
    // Bouton « retour » du navigateur : même animation, sauf si l'appareil a déjà la sienne (glissé
    // du bord sur iPhone). L'adresse a déjà changé : la page quittée est celle encore affichée.
    const historique = (e: PopStateEvent) => {
      if (retourEnCours.current) {
        retourEnCours.current = false;
        return;
      }
      ecrireProfondeur(lireProfondeur() - 1);
      if (e.hasUAVisualTransition || cheminAffiche.current === window.location.pathname) return;
      animer(() => (cheminAffiche.current === window.location.pathname ? undefined : attendreChemin(() => {})), null, cheminAffiche.current);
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

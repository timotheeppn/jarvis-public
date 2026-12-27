"use client";

import { ChevronDown } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";

import { TELEPHONE } from "@/lib/accueil";

// Même condition que la variante hud: (Jarvis tient sur un écran) : PC et grand iPad en paysage.
const GRAND_ECRAN = "(min-width: 80rem) and (min-height: 43rem)";
const PAUSE_MS = 900; // après une bascule : on ignore l'inertie du pavé tactile ou de la molette
// Dernière vue affichée (le temps de l'onglet) : on y revient par le bouton retour du navigateur ;
// le bouton « Menu » la choisit selon la page quittée (Transitions). Jamais effacée à la lecture : l'accueil
// peut être recréé pendant une navigation.
export const CLE_VUE = "jarvis:vue-accueil";
// Onglet « Jarvis » touché depuis l'accueil (BarreOnglets) : retour sur la vue 1.
export const EVENEMENT_JARVIS = "jarvis:vue-1";

/** Un élément sous `cible` peut-il encore défiler dans ce sens ? (liste du chat, tableau long…) */
function defileDedans(cible: EventTarget | null, dy: number, borne: Element) {
  for (let el = cible instanceof Element ? cible : null; el && el !== borne.parentElement; el = el.parentElement) {
    const s = getComputedStyle(el);
    if (!/(auto|scroll)/.test(s.overflowY) || el.scrollHeight <= el.clientHeight + 1) continue;
    if (dy > 0 ? el.scrollTop + el.clientHeight < el.scrollHeight - 1 : el.scrollTop > 0) return true;
  }
  return false;
}

/**
 * Accueil en deux vues distinctes, sur grand écran en paysage : Jarvis (vue 1), puis le tableau
 * de bord (vue 2). Un geste vers le bas (molette, pavé tactile, glissé, Page suivante) bascule
 * d'un coup : le tableau monte par-dessus pendant que Jarvis recule ; vers le haut, l'inverse.
 * Jamais d'entre-deux : l'animation (globals.css, .deux-vues) va toujours au bout. La vue
 * cachée est `inert` (ni focus ni clic). Revenir à l'accueil ramène à la dernière vue
 * affichée, sans animation (le bouton « Menu », lui, choisit selon la page quittée). Ailleurs, le tableau suit simplement Jarvis.
 * `telephone` : la vue du bas sur téléphone et iPad en portrait (les cartes des onglets), avec le même
 * geste et la même transition ; sans elle, l'accueil y défile normalement.
 */
export default function DeuxVues({ haut, bas, telephone }: { haut: ReactNode; bas: ReactNode; telephone?: ReactNode }) {
  const [vue, setVue] = useState<1 | 2>(1);
  const [actif, setActif] = useState(false);
  const [instantane, setInstantane] = useState(false); // retour sur la vue 2 : pas d'animation
  const zoneBas = useRef<HTMLDivElement>(null);
  const vueRef = useRef<1 | 2>(1);
  const pause = useRef(0);
  const versCartes = useRef(() => {});
  const deuxSurTelephone = Boolean(telephone);

  useEffect(() => {
    const mq = matchMedia(deuxSurTelephone ? `${GRAND_ECRAN}, ${TELEPHONE}` : GRAND_ECRAN);
    const suivre = () => {
      setActif(mq.matches);
      if (!mq.matches) aller(1, true);
    };
    const aller = (v: 1 | 2, force = false) => {
      if (vueRef.current === v || (!force && Date.now() < pause.current)) return;
      pause.current = Date.now() + PAUSE_MS;
      vueRef.current = v;
      setVue(v);
      sessionStorage.setItem(CLE_VUE, String(v));
      if (v === 2) zoneBas.current?.scrollTo({ top: 0 });
    };
    // Vers le bas sur Jarvis → tableau ; vers le haut en haut du tableau → Jarvis. Sinon, le
    // défilement normal (dans la discussion, dans un tableau plus haut que l'écran).
    const geste = (dy: number, cible: EventTarget | null) => {
      if (!mq.matches || Math.abs(dy) < 4 || !zoneBas.current || document.querySelector("dialog[open]")) return false; // menu ouvert : on ne bascule pas
      const zone = vueRef.current === 1 ? zoneBas.current.previousElementSibling! : zoneBas.current;
      if (defileDedans(cible, dy, zone)) return false;
      if (dy > 0 && vueRef.current === 1) aller(2);
      else if (dy < 0 && vueRef.current === 2) aller(1);
      else return Date.now() < pause.current; // inertie juste après une bascule : on l'absorbe
      return true;
    };
    const roue = (e: WheelEvent) => {
      if (geste(e.deltaY, e.target)) e.preventDefault();
    };
    // Au doigt, ce qui peut défiler se juge au départ du geste : un défilement qui finit en haut des
    // cartes ne doit pas, en plus, ramener à Jarvis. Un glissé plutôt horizontal ne compte pas.
    let depart: { x: number; y: number; bas: boolean; haut: boolean } | null = null;
    const toucher = (e: TouchEvent) => {
      const t = e.touches[0];
      const zone = vueRef.current === 1 ? zoneBas.current?.previousElementSibling : zoneBas.current;
      depart = t && zone && e.touches.length === 1 ? { x: t.clientX, y: t.clientY, bas: !defileDedans(e.target, 1, zone), haut: !defileDedans(e.target, -1, zone) } : null;
    };
    const lacher = (e: TouchEvent) => {
      const t = e.changedTouches[0];
      if (depart && t) {
        const dy = depart.y - t.clientY;
        if (Math.abs(dy) > 60 && Math.abs(dy) > Math.abs(depart.x - t.clientX) && (dy > 0 ? depart.bas : depart.haut)) geste(dy, null);
      }
      depart = null;
    };
    const surJarvis = () => aller(1, true);
    versCartes.current = () => aller(2, true);
    const touche = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).closest("input, textarea, select, [contenteditable]")) return;
      if (e.key === "PageDown") geste(1e3, null) && e.preventDefault();
      if (e.key === "PageUp" && (zoneBas.current?.scrollTop ?? 0) <= 0) geste(-1e3, null) && e.preventDefault();
    };
    suivre();
    let reprise: number | undefined;
    if (mq.matches && sessionStorage.getItem(CLE_VUE) === "2") {
      setInstantane(true);
      aller(2, true);
      pause.current = 0;
      reprise = window.setTimeout(() => setInstantane(false), 50);
    }
    mq.addEventListener("change", suivre);
    addEventListener("wheel", roue, { passive: false });
    addEventListener("touchstart", toucher, { passive: true });
    addEventListener("touchend", lacher, { passive: true });
    addEventListener("keydown", touche);
    addEventListener(EVENEMENT_JARVIS, surJarvis);
    return () => {
      clearTimeout(reprise);
      mq.removeEventListener("change", suivre);
      removeEventListener("wheel", roue);
      removeEventListener("touchstart", toucher);
      removeEventListener("touchend", lacher);
      removeEventListener("keydown", touche);
      removeEventListener(EVENEMENT_JARVIS, surJarvis);
    };
  }, [deuxSurTelephone]);

  return (
    <div
      className="deux-vues"
      data-telephone={deuxSurTelephone || undefined}
      data-vue={vue}
      data-instantane={instantane || undefined}
    >
      <div className="deux-vues-haut" inert={actif && vue === 2}>
        {haut}
        {telephone && (
          <button type="button" className="vers-cartes md:hidden" onClick={() => versCartes.current()}>
            Mes onglets
            <ChevronDown aria-hidden size={20} />
          </button>
        )}
      </div>
      <div ref={zoneBas} className={`deux-vues-bas hidden lg:block ${telephone ? "max-md:block" : ""}`} inert={actif && vue === 1}>
        <div className="h-full max-md:hidden">{bas}</div>
        {telephone && <div className="h-full md:hidden">{telephone}</div>}
      </div>
    </div>
  );
}

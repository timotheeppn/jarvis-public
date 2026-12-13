"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";

// Même condition que la variante hud: (Jarvis tient sur un écran) : PC et grand iPad en paysage.
const GRAND_ECRAN = "(min-width: 80rem) and (min-height: 43rem)";
const PAUSE_MS = 900; // après une bascule : on ignore l'inertie du pavé tactile ou de la molette
// Vue d'où l'on a quitté l'accueil (le temps de l'onglet) : on y revient au retour d'une page.
const CLE_VUE = "jarvis:vue-accueil";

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
 * cachée est `inert` (ni focus ni clic). Partir d'un lien de la vue 2 puis revenir à l'accueil
 * ramène à la vue 2, sans animation. Ailleurs, le tableau suit simplement Jarvis.
 */
export default function DeuxVues({ haut, bas }: { haut: ReactNode; bas: ReactNode }) {
  const [vue, setVue] = useState<1 | 2>(1);
  const [actif, setActif] = useState(false);
  const [instantane, setInstantane] = useState(false); // retour sur la vue 2 : pas d'animation
  const zoneBas = useRef<HTMLDivElement>(null);
  const vueRef = useRef<1 | 2>(1);
  const pause = useRef(0);

  useEffect(() => {
    const mq = matchMedia(GRAND_ECRAN);
    const suivre = () => {
      setActif(mq.matches);
      if (!mq.matches) aller(1, true);
    };
    const aller = (v: 1 | 2, force = false) => {
      if (vueRef.current === v || (!force && Date.now() < pause.current)) return;
      pause.current = Date.now() + PAUSE_MS;
      vueRef.current = v;
      setVue(v);
      if (v === 2) zoneBas.current?.scrollTo({ top: 0 });
    };
    // Vers le bas sur Jarvis → tableau ; vers le haut en haut du tableau → Jarvis. Sinon, le
    // défilement normal (dans la discussion, dans un tableau plus haut que l'écran).
    const geste = (dy: number, cible: EventTarget | null) => {
      if (!mq.matches || Math.abs(dy) < 4 || !zoneBas.current) return false;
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
    let departY: number | null = null;
    const toucher = (e: TouchEvent) => (departY = e.touches[0]?.clientY ?? null);
    const lacher = (e: TouchEvent) => {
      const finY = e.changedTouches[0]?.clientY;
      if (departY !== null && finY !== undefined && Math.abs(departY - finY) > 60) geste(departY - finY, e.target);
      departY = null;
    };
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
    sessionStorage.removeItem(CLE_VUE);
    mq.addEventListener("change", suivre);
    addEventListener("wheel", roue, { passive: false });
    addEventListener("touchstart", toucher, { passive: true });
    addEventListener("touchend", lacher, { passive: true });
    addEventListener("keydown", touche);
    return () => {
      clearTimeout(reprise);
      mq.removeEventListener("change", suivre);
      removeEventListener("wheel", roue);
      removeEventListener("touchstart", toucher);
      removeEventListener("touchend", lacher);
      removeEventListener("keydown", touche);
    };
  }, []);

  return (
    <div
      className="deux-vues"
      data-vue={vue}
      data-instantane={instantane || undefined}
      // Un lien suivi depuis l'une des vues : on la retient pour le retour à l'accueil.
      onClickCapture={(e) => {
        if ((e.target as Element).closest("a[href]")) sessionStorage.setItem(CLE_VUE, String(vueRef.current));
      }}
    >
      <div className="deux-vues-haut" inert={actif && vue === 2}>
        {haut}
      </div>
      <div ref={zoneBas} className="deux-vues-bas hidden lg:block" inert={actif && vue === 1}>
        {bas}
      </div>
    </div>
  );
}

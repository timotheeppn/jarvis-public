"use client";

import { useEffect, useRef } from "react";

/**
 * Nébuleuse du centre, vivante : des nappes de brume chaude qui dérivent et se mélangent, une
 * respiration lente (la brume s'éclaire et se dilate toutes les 7 s), deux lumières douces qui
 * tournent dedans, et ~340 grains de poussière en rotation lente qui scintillent. Décorative.
 *
 * Les teintes viennent des jetons CSS `--nebuleuse-1..3` (triplets « r, g, b ») : changer de
 * thème (ambre, sauge, clair) recolore la brume sans toucher à ce fichier. Elles sont relues
 * quand les attributs `data-theme` ou `data-mode` changent (le mode suit aussi le système).
 *
 * Coût : 7 dégradés et ~340 points par image ; arrêtée quand l'onglet est caché ou la
 * nébuleuse hors écran ; une seule image fixe si l'utilisateur limite les animations.
 * `ips` borne les images par seconde (0 : image fixe) là où elle reste affichée toute la journée.
 */

type Nappe = { x: number; y: number; r: number; teinte: 0 | 1 | 2; alpha: number; vitesse: number; phase: number };
// Poussière : chaque grain tourne autour du centre (plus vite près du centre) et oscille un peu.
type Grain = { a: number; d: number; vitesse: number; taille: number; alpha: number; phase: number; chaud: boolean };
// Lumières : deux halos doux qui font le tour de la nébuleuse sur des ellipses lentes.
type Lumiere = { rx: number; ry: number; vitesse: number; phase: number; r: number; alpha: number };

const NB_GRAINS = 340;
const RESPIRATION_S = 7; // une inspiration-expiration complète

function creer(): { nappes: Nappe[]; grains: Grain[]; lumieres: Lumiere[] } {
  const nappes: Nappe[] = [
    { x: 0, y: 0, r: 0.42, teinte: 0, alpha: 0.34, vitesse: 0.16, phase: 0 },
    { x: -0.18, y: 0.1, r: 0.5, teinte: 1, alpha: 0.2, vitesse: 0.11, phase: 1.7 },
    { x: 0.2, y: -0.14, r: 0.46, teinte: 2, alpha: 0.13, vitesse: 0.13, phase: 3.1 },
    { x: 0.06, y: 0.2, r: 0.32, teinte: 0, alpha: 0.18, vitesse: 0.19, phase: 4.4 },
    { x: -0.1, y: -0.22, r: 0.3, teinte: 1, alpha: 0.14, vitesse: 0.15, phase: 5.2 },
  ];
  const grains = Array.from({ length: NB_GRAINS }, () => {
    const d = 0.04 + Math.pow(Math.random(), 0.8) * 0.66;
    return {
      a: Math.random() * Math.PI * 2,
      d,
      vitesse: (0.05 + Math.random() * 0.05) / Math.max(d, 0.15), // rotation différentielle douce
      // Quelques grains plus brillants (5 %) donnent du relief à la poussière.
      ...(Math.random() < 0.05 ? { taille: 1.1 + Math.random() * 0.6, alpha: 0.55 + Math.random() * 0.3 } : { taille: 0.25 + Math.random() * 0.9, alpha: 0.12 + Math.random() * 0.5 }),
      phase: Math.random() * 6.28,
      chaud: Math.random() < 0.45,
    };
  });
  const lumieres: Lumiere[] = [
    { rx: 0.3, ry: 0.18, vitesse: 0.12, phase: 0, r: 0.2, alpha: 0.22 },
    { rx: 0.22, ry: 0.3, vitesse: -0.08, phase: 2.6, r: 0.16, alpha: 0.16 },
  ];
  return { nappes, grains, lumieres };
}

type Teintes = { nappes: string[]; lumiere: string; poussiere: string; clair: boolean };

function lireTeintes(): Teintes {
  const s = getComputedStyle(document.documentElement);
  const lire = (v: string, defaut: string) => s.getPropertyValue(v).trim() || defaut;
  return {
    nappes: ["--nebuleuse-1", "--nebuleuse-2", "--nebuleuse-3"].map((v) => lire(v, "212, 163, 115")),
    lumiere: lire("--nebuleuse-lumiere", "255, 244, 228"),
    poussiere: lire("--nebuleuse-poussiere", "255, 248, 238"),
    // Thème clair : additionner des couleurs sur un fond clair donne un voile délavé ; on peint.
    clair: lire("--nebuleuse-clair", "0") === "1",
  };
}

// Grain : petite texture de bruit, dessinée une fois puis répétée (pas de calcul par image).
function texteGrain(): HTMLCanvasElement {
  const c = document.createElement("canvas");
  c.width = c.height = 96;
  const g = c.getContext("2d")!;
  const img = g.createImageData(96, 96);
  for (let i = 0; i < img.data.length; i += 4) {
    const v = Math.random() * 255;
    img.data[i] = img.data[i + 1] = img.data[i + 2] = v;
    img.data[i + 3] = 10; // très discret
  }
  g.putImageData(img, 0, 0);
  return c;
}

export default function Galaxie({ className = "", ips }: { className?: string; ips?: number }) {
  const toile = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = toile.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    const { nappes, grains, lumieres } = creer();
    const grain = ctx.createPattern(texteGrain(), "repeat");
    let teintes = lireTeintes();
    const fixe = ips === 0 || window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const intervalle = ips ? 1000 / ips : 0;
    let l = 0;
    let h = 0;
    let visible = true;
    let anim = 0;
    let dernier = 0;
    let t = 0;

    const dessiner = () => {
      const cx = l / 2;
      const cy = h / 2;
      const R = Math.min(l, h) / 2;
      // Respiration : toute la brume s'éclaire et se dilate doucement, puis revient.
      const souffle = Math.sin((t * 2 * Math.PI) / RESPIRATION_S);
      const eclat = 0.82 + 0.18 * souffle;
      const dilatation = 1 + 0.06 * souffle;
      ctx.clearRect(0, 0, l, h);
      const { nappes: tn, lumiere, poussiere, clair } = teintes;
      ctx.globalCompositeOperation = clair ? "source-over" : "lighter";
      // Thème clair : brume plus dense et cœur plus net (moins de flou), sinon l'orange se perd.
      const force = clair ? 2 : 1;
      const milieu = clair ? 0.6 : 0.35;
      for (const n of nappes) {
        // Dérive sur une ellipse propre à chaque nappe ; elles se croisent et se mélangent.
        const x = cx + (n.x + 0.09 * Math.cos(t * n.vitesse + n.phase)) * R;
        const y = cy + (n.y + 0.07 * Math.sin(t * n.vitesse * 1.3 + n.phase)) * R;
        const r = n.r * R * dilatation * (1 + 0.05 * Math.sin(t * 0.4 + n.phase));
        const alpha = Math.min(1, n.alpha * eclat * force);
        const g = ctx.createRadialGradient(x, y, 0, x, y, r);
        g.addColorStop(0, `rgba(${tn[n.teinte]}, ${alpha})`);
        g.addColorStop(0.55, `rgba(${tn[n.teinte]}, ${alpha * milieu})`);
        g.addColorStop(1, `rgba(${tn[n.teinte]}, 0)`);
        ctx.fillStyle = g;
        ctx.fillRect(x - r, y - r, r * 2, r * 2);
      }
      // Lumières en mouvement : deux halos clairs qui tournent lentement dans la brume.
      for (const m of lumieres) {
        const ang = t * m.vitesse + m.phase;
        const x = cx + Math.cos(ang) * m.rx * R;
        const y = cy + Math.sin(ang) * m.ry * R;
        const r = m.r * R;
        const g = ctx.createRadialGradient(x, y, 0, x, y, r);
        g.addColorStop(0, `rgba(${lumiere}, ${m.alpha * eclat * force})`);
        g.addColorStop(0.4, `rgba(${tn[0]}, ${m.alpha * 0.4 * eclat})`);
        g.addColorStop(1, `rgba(${tn[0]}, 0)`);
        ctx.fillStyle = g;
        ctx.fillRect(x - r, y - r, r * 2, r * 2);
      }
      // Poussière : grains qui tournent, ondulent et scintillent. Densité adaptée à la taille :
      // un petit écran (téléphone) dessine moins de grains, pour la même impression.
      const nb = Math.round(grains.length * Math.min(1, Math.max(0.4, R / 320)));
      for (let i = 0; i < nb; i++) {
        const p = grains[i];
        const ang = p.a + p.vitesse * t;
        const d = p.d * dilatation * (1 + 0.03 * Math.sin(t * 0.7 + p.phase));
        const a = p.alpha * (0.6 + 0.4 * Math.sin(t * 1.1 + p.phase));
        ctx.fillStyle = p.chaud ? `rgba(${tn[0]}, ${a})` : `rgba(${poussiere}, ${a})`;
        ctx.beginPath();
        ctx.arc(cx + Math.cos(ang) * d * R, cy + Math.sin(ang) * d * R * 0.82, p.taille, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalCompositeOperation = "source-over";
      if (grain) {
        // « source-atop » : le grain ne se pose que là où il y a déjà de la brume, avec sa
        // transparence. Pas de bord net, donc pas de cadre visible autour de la nébuleuse.
        ctx.globalCompositeOperation = "source-atop";
        ctx.fillStyle = grain;
        ctx.fillRect(0, 0, l, h);
        ctx.globalCompositeOperation = "source-over";
      }
    };

    const boucle = (maintenant: number) => {
      anim = requestAnimationFrame(boucle);
      if (maintenant - dernier < intervalle) return;
      const dt = dernier ? Math.min(0.05 + intervalle / 1000, (maintenant - dernier) / 1000) : 0;
      dernier = maintenant;
      t += dt;
      dessiner();
    };
    const demarrer = () => {
      if (fixe || anim || !visible || document.hidden) return;
      dernier = 0;
      anim = requestAnimationFrame(boucle);
    };
    const arreter = () => {
      cancelAnimationFrame(anim);
      anim = 0;
    };

    const taille = new ResizeObserver(([e]) => {
      const dpr = window.devicePixelRatio || 1;
      l = e.contentRect.width;
      h = e.contentRect.height;
      canvas.width = Math.round(l * dpr);
      canvas.height = Math.round(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      dessiner();
    });
    taille.observe(canvas);
    const vue = new IntersectionObserver(([e]) => {
      visible = e.isIntersecting;
      if (visible) demarrer();
      else arreter();
    });
    vue.observe(canvas);
    const onglet = () => (document.hidden ? arreter() : demarrer());
    document.addEventListener("visibilitychange", onglet);
    // Changement de couleurs ou de mode (Jarvis ou système) : on relit les teintes et on redessine.
    const relire = () => {
      teintes = lireTeintes();
      dessiner();
    };
    const theme = new MutationObserver(relire);
    theme.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme", "data-mode"] });

    demarrer();
    return () => {
      arreter();
      taille.disconnect();
      vue.disconnect();
      theme.disconnect();
      document.removeEventListener("visibilitychange", onglet);
    };
  }, [ips]);

  return <canvas ref={toile} aria-hidden className={`block h-full w-full ${className}`} />;
}

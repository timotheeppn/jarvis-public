"use client";

import { Crosshair, Search, X } from "lucide-react";
import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";

import type { Galaxie, NoeudGalaxie, TypeNoeudGalaxie } from "@/lib/types";

/*
 * Galaxie des cours : graphe de forces dessiné sur un canvas, sans dépendance.
 * Moteur repris du web-graph de « second-brain » (Jonathan, MIT, voir NOTICE) : répulsion entre
 * nœuds, ressorts sur les liens, gravité vers le centre, refroidissement ; zoom à la molette,
 * déplacement, glisser un nœud. Ajouts pour Jarvis : pincer pour zoomer (iPhone, iPad),
 * recherche et panneau en React, couleurs lisibles en thème clair et sombre.
 */

const TYPES: Record<
  TypeNoeudGalaxie,
  { nom: string; couleur: string; base: number }
> = {
  periode: { nom: "Périodes", couleur: "#b99a62", base: 13 },
  matiere: { nom: "Matières", couleur: "#6886a3", base: 8 },
  notion: { nom: "Notions", couleur: "#8c80ab", base: 5 },
  fichier: { nom: "Fichiers", couleur: "#999ca1", base: 3 },
};
const NOMS_TYPE: Record<TypeNoeudGalaxie, string> = {
  periode: "Période",
  matiere: "Matière",
  notion: "Notion",
  fichier: "Fichier",
};
const CLE = "jarvis-galaxie-masques";

type Noeud = NoeudGalaxie & {
  x: number;
  y: number;
  vx: number;
  vy: number;
  deg: number;
  r0: number;
  voisins: Set<Noeud>;
};
type Lien = { s: Noeud; t: Noeud; arbre: boolean; pourquoi?: string };
type Vue = { x: number; y: number; k: number };

const simple = (t: string) =>
  t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

/** Lien vers la liste Cours pour un nœud : sa fiche (fichier) ou une recherche par son nom. */
function hrefNoeud(n: NoeudGalaxie) {
  return n.type === "fichier" && n.fichier
    ? `/cours?fichier=${n.fichier}`
    : `/cours?q=${encodeURIComponent(n.nom)}`;
}

export default function GalaxieVue({ galaxie }: { galaxie: Galaxie }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [masques, setMasques] = useState<Set<TypeNoeudGalaxie>>(
    () => new Set(["fichier"]),
  );
  const [choisi, setChoisi] = useState<Noeud | null>(null);
  const [question, setQuestion] = useState("");
  // Pont entre React (panneau, recherche) et le moteur (boucle d'animation hors React).
  const moteur = useRef<{
    choisir: (n: Noeud | null, centrer?: boolean) => void;
    recentrer: () => void;
    redessiner: () => void;
  } | null>(null);
  const etat = useRef({ masques, choisi: null as Noeud | null, question: "" });

  const { noeuds, liens } = useMemo(() => {
    const noeuds: Noeud[] = galaxie.noeuds.map((n) => ({
      ...n,
      x: 0,
      y: 0,
      vx: 0,
      vy: 0,
      deg: 0,
      r0: 0,
      voisins: new Set<Noeud>(),
    }));
    const parId = new Map(noeuds.map((n) => [n.id, n]));
    const liens: Lien[] = [];
    for (const l of galaxie.liens) {
      const s = parId.get(l.s),
        t = parId.get(l.t);
      if (!s || !t) continue;
      liens.push({
        s,
        t,
        arbre: l.rel === "arbre" || l.rel === "fichier",
        pourquoi: l.pourquoi,
      });
      s.deg++;
      t.deg++;
      s.voisins.add(t);
      t.voisins.add(s);
    }
    for (const n of noeuds) n.r0 = TYPES[n.type].base + Math.sqrt(n.deg) * 1.6;
    return { noeuds, liens };
  }, [galaxie]);

  // Types masqués : retenus par appareil.
  useEffect(() => {
    try {
      const lus = JSON.parse(localStorage.getItem(CLE) ?? "null");
      if (Array.isArray(lus))
        setMasques(
          new Set(lus.filter((t): t is TypeNoeudGalaxie => t in TYPES)),
        );
    } catch {
      /* réglage illisible : valeurs par défaut */
    }
  }, []);

  useEffect(() => {
    etat.current.masques = masques;
    try {
      localStorage.setItem(CLE, JSON.stringify([...masques]));
    } catch {
      /* stockage plein ou interdit */
    }
    moteur.current?.redessiner();
  }, [masques]);

  useEffect(() => {
    etat.current.question = simple(question.trim());
    moteur.current?.redessiner();
  }, [question]);

  // ─── Moteur : simulation, dessin, gestes ───────────────────────────
  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    let graine = 42;
    const hasard = () => (graine = (graine * 16807) % 2147483647) / 2147483647;
    for (const n of noeuds) {
      const a = hasard() * Math.PI * 2,
        d = Math.sqrt(hasard()) * Math.sqrt(noeuds.length) * 40;
      n.x = Math.cos(a) * d;
      n.y = Math.sin(a) * d;
    }
    const vue: Vue = { x: 0, y: 0, k: 1 };
    let L = 0,
      H = 0,
      dpr = 1,
      chaleur = 1,
      boucle = false,
      survol: Noeud | null = null;
    let tenu: Noeud | null = null,
      glisse: { x: number; y: number; vx: number; vy: number } | null = null,
      bouge = false;
    let pince: { d: number; k: number; wx: number; wy: number } | null = null;
    const doigts = new Map<number, { x: number; y: number }>();
    let touchee = false; // vue déplacée ou zoomée à la main : plus de recadrage automatique

    const visible = (n: Noeud) => !etat.current.masques.has(n.type);
    const R = (n: Noeud) => n.r0;
    const rayonEcran = (n: Noeud) => R(n) * Math.max(0.5, Math.min(vue.k, 2.2));
    const versEcran = (x: number, y: number) => [
      (x - vue.x) * vue.k + L / 2,
      (y - vue.y) * vue.k + H / 2,
    ];
    const versMonde = (sx: number, sy: number) => [
      (sx - L / 2) / vue.k + vue.x,
      (sy - H / 2) / vue.k + vue.y,
    ];
    const css = (v: string) =>
      getComputedStyle(canvas).getPropertyValue(v).trim();
    const trouve = (n: Noeud) =>
      !!etat.current.question && simple(n.nom).includes(etat.current.question);

    function pas() {
      const vis = noeuds.filter(visible),
        nb = vis.length;
      for (let i = 0; i < nb; i++) {
        const a = vis[i];
        for (let j = i + 1; j < nb; j++) {
          const b = vis[j];
          let dx = a.x - b.x,
            dy = a.y - b.y,
            d2 = dx * dx + dy * dy;
          if (d2 > 640000) continue;
          if (d2 < 1) {
            dx = hasard() - 0.5;
            dy = hasard() - 0.5;
            d2 = 1;
          }
          // Les gros nœuds (périodes, matières) se repoussent plus : le cœur reste lisible.
          const f = (2600 * chaleur * Math.max(1, (a.r0 + b.r0) / 12)) / d2,
            d = Math.sqrt(d2),
            fx = (dx / d) * f,
            fy = (dy / d) * f;
          a.vx += fx;
          a.vy += fy;
          b.vx -= fx;
          b.vy -= fy;
        }
      }
      for (const l of liens) {
        if (!visible(l.s) || !visible(l.t)) continue;
        const dx = l.t.x - l.s.x,
          dy = l.t.y - l.s.y,
          d = Math.sqrt(dx * dx + dy * dy) || 1;
        const repos = (l.arbre ? 35 : 90) + R(l.s) + R(l.t);
        const f = (d - repos) * (l.arbre ? 0.08 : 0.02) * chaleur,
          fx = (dx / d) * f,
          fy = (dy / d) * f;
        l.s.vx += fx;
        l.s.vy += fy;
        l.t.vx -= fx;
        l.t.vy -= fy;
      }
      for (const a of vis) {
        a.vx -= a.x * 0.004 * chaleur;
        a.vy -= a.y * 0.004 * chaleur;
        if (a === tenu) {
          a.vx = a.vy = 0;
          continue;
        }
        a.vx *= 0.6;
        a.vy *= 0.6;
        a.x += a.vx;
        a.y += a.vy;
      }
      chaleur = Math.max(chaleur * 0.985, tenu ? 0.3 : 0);
    }

    function veutTitre(n: Noeud, foyer: Noeud | null) {
      if (n === foyer || trouve(n) || (foyer && foyer.voisins.has(n)))
        return true;
      if (n.type === "periode" || n.type === "matiere") return true;
      if (n.type === "notion") return vue.k > 0.9;
      return vue.k > 1.8;
    }

    function dessiner() {
      ctx!.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx!.clearRect(0, 0, L, H);
      const foyer = etat.current.choisi ?? survol;
      const allume = (n: Noeud) =>
        !foyer || n === foyer || foyer.voisins.has(n);
      const texte = css("--texte"),
        doux = css("--texte-doux"),
        accent = css("--accent");
      ctx!.lineCap = "round";
      for (const l of liens) {
        if (!visible(l.s) || !visible(l.t)) continue;
        const actif = foyer && (l.s === foyer || l.t === foyer);
        const [x1, y1] = versEcran(l.s.x, l.s.y),
          [x2, y2] = versEcran(l.t.x, l.t.y);
        ctx!.globalAlpha = actif ? 0.85 : foyer ? 0.06 : l.arbre ? 0.25 : 0.4;
        ctx!.strokeStyle = actif ? accent : doux;
        ctx!.lineWidth =
          (actif ? 1.6 : 1) * Math.min(1.5, Math.max(0.6, vue.k));
        ctx!.beginPath();
        ctx!.moveTo(x1, y1);
        ctx!.lineTo(x2, y2);
        ctx!.stroke();
      }
      for (const n of noeuds) {
        if (!visible(n)) continue;
        const [x, y] = versEcran(n.x, n.y),
          r = rayonEcran(n);
        if (x < -60 || y < -60 || x > L + 60 || y > H + 60) continue;
        ctx!.globalAlpha = allume(n) ? 1 : 0.16;
        ctx!.beginPath();
        ctx!.arc(x, y, r, 0, Math.PI * 2);
        ctx!.fillStyle = TYPES[n.type].couleur;
        ctx!.fill();
        if (n === etat.current.choisi || trouve(n)) {
          ctx!.lineWidth = 2.5;
          ctx!.strokeStyle = accent;
          ctx!.stroke();
        } else if (n === survol) {
          ctx!.lineWidth = 1.5;
          ctx!.strokeStyle = texte;
          ctx!.stroke();
        }
      }
      // Titres en second passage : aucun nœud ne passe par-dessus un titre. Du plus important
      // au moins important (choisi et ses voisins, périodes, grosses matières, notions) ; un
      // titre qui en recouvrirait un déjà posé n'est pas écrit : il apparaît en zoomant.
      const taille = Math.max(11, Math.min(14, 10 + vue.k * 1.8));
      const rang = (n: Noeud) =>
        n === foyer || trouve(n)
          ? 0
          : foyer?.voisins.has(n)
            ? 1
            : n.type === "periode"
              ? 2
              : n.type === "matiere"
                ? 3
                : 4;
      const poses: [number, number, number, number][] = [];
      ctx!.textAlign = "center";
      ctx!.textBaseline = "top";
      ctx!.globalAlpha = 1;
      const candidats = noeuds
        .filter(
          (n) => visible(n) && veutTitre(n, foyer) && (allume(n) || trouve(n)),
        )
        .sort((a, b) => rang(a) - rang(b) || b.deg - a.deg);
      for (const n of candidats) {
        const [x, y] = versEcran(n.x, n.y);
        if (x < -60 || y < -60 || x > L + 60 || y > H + 60) continue;
        const titre = n.nom.length > 32 ? `${n.nom.slice(0, 30)}…` : n.nom;
        ctx!.font = `${n === foyer ? 700 : n.type === "periode" ? 650 : n.type === "matiere" ? 550 : 450} ${taille}px system-ui, sans-serif`;
        const l = ctx!.measureText(titre).width,
          haut = y + rayonEcran(n) + 4;
        const boite: [number, number, number, number] = [
          x - l / 2 - 2,
          haut,
          x + l / 2 + 2,
          haut + taille + 2,
        ];
        if (
          rang(n) > 1 &&
          poses.some(
            (p) =>
              boite[0] < p[2] &&
              boite[2] > p[0] &&
              boite[1] < p[3] &&
              boite[3] > p[1],
          )
        )
          continue;
        poses.push(boite);
        ctx!.fillStyle = n === foyer || n.type === "periode" ? texte : doux;
        ctx!.fillText(titre, x, haut);
      }
      ctx!.globalAlpha = 1;
    }

    function animer() {
      pas();
      dessiner();
      if (chaleur > 0.01 || tenu) return requestAnimationFrame(animer);
      boucle = false;
      // Première mise en place finie : cadrer la galaxie, si on n'a pas encore touché à la vue.
      if (!touchee) recentrer();
      touchee = true;
    }
    function chauffer(a = 0.5) {
      chaleur = Math.max(chaleur, a);
      if (!boucle) {
        boucle = true;
        requestAnimationFrame(animer);
      }
    }

    function noeudEn(sx: number, sy: number) {
      const [wx, wy] = versMonde(sx, sy);
      let meilleur: Noeud | null = null,
        md = Infinity;
      const marge = (doigts.size ? 14 : 4) / vue.k; // au doigt, cible plus large
      for (const n of noeuds) {
        if (!visible(n)) continue;
        const d = Math.hypot(n.x - wx, n.y - wy);
        if (d < rayonEcran(n) / vue.k + marge && d < md) {
          meilleur = n;
          md = d;
        }
      }
      return meilleur;
    }

    function animerVers(cible: Vue) {
      const depart = { ...vue },
        t0 = performance.now();
      const etape = (t: number) => {
        const p = Math.min(1, (t - t0) / 350),
          e = 1 - Math.pow(1 - p, 3);
        vue.x = depart.x + (cible.x - depart.x) * e;
        vue.y = depart.y + (cible.y - depart.y) * e;
        vue.k = depart.k + (cible.k - depart.k) * e;
        dessiner();
        if (p < 1) requestAnimationFrame(etape);
      };
      requestAnimationFrame(etape);
    }

    function recentrer() {
      const vis = noeuds.filter(visible);
      if (!vis.length) return;
      // Cadre sur 96 % des nœuds : un nœud isolé loin du reste ne rapetisse pas toute la galaxie.
      const borne = (v: number[], p: number) =>
        v.sort((a, b) => a - b)[Math.round((v.length - 1) * p)];
      const xs = vis.map((n) => n.x),
        ys = vis.map((n) => n.y);
      const [x0, x1, y0, y1] = [
        borne(xs, 0.02),
        borne(xs, 0.98),
        borne(ys, 0.02),
        borne(ys, 0.98),
      ];
      const haut = 120; // barre de recherche et pastilles, en haut du cadre
      vue.k = Math.min(
        2,
        Math.max(
          0.15,
          Math.min((L - 60) / (x1 - x0 + 1), (H - haut - 40) / (y1 - y0 + 1)),
        ),
      );
      vue.x = (x0 + x1) / 2;
      vue.y = (y0 + y1) / 2 - haut / 2 / vue.k;
      dessiner();
    }

    function choisir(n: Noeud | null, centrer = false) {
      etat.current.choisi = n;
      setChoisi(n);
      if (n && centrer) {
        touchee = true;
        // Le nœud se place hors du panneau : à gauche sur grand écran, en haut sinon.
        const k = Math.max(vue.k, 1.6),
          large = L >= 1024;
        animerVers({
          x: n.x + (large ? 170 / k : 0),
          y: n.y + (large ? 0 : (H * 0.25) / k),
          k,
        });
      } else dessiner();
    }

    function redimensionner() {
      dpr = window.devicePixelRatio || 1;
      L = canvas!.clientWidth;
      H = canvas!.clientHeight;
      canvas!.width = L * dpr;
      canvas!.height = H * dpr;
      dessiner();
    }

    // Gestes : un doigt (ou la souris) déplace la vue ou un nœud ; deux doigts zooment.
    const position = (ev: PointerEvent) => {
      const r = canvas!.getBoundingClientRect();
      return { x: ev.clientX - r.left, y: ev.clientY - r.top };
    };
    function debutPince() {
      const [a, b] = [...doigts.values()];
      const [wx, wy] = versMonde((a.x + b.x) / 2, (a.y + b.y) / 2);
      pince = { d: Math.hypot(a.x - b.x, a.y - b.y) || 1, k: vue.k, wx, wy };
      tenu = null;
      glisse = null;
      bouge = true;
    }
    function bas(ev: PointerEvent) {
      touchee = true;
      canvas!.setPointerCapture(ev.pointerId);
      const p = position(ev);
      doigts.set(ev.pointerId, p);
      if (doigts.size === 2) return debutPince();
      bouge = false;
      const n = noeudEn(p.x, p.y);
      if (n) {
        tenu = n;
        chauffer(0.3);
      } else glisse = { x: p.x, y: p.y, vx: vue.x, vy: vue.y };
    }
    function deplace(ev: PointerEvent) {
      const p = position(ev);
      if (doigts.has(ev.pointerId)) doigts.set(ev.pointerId, p);
      if (pince && doigts.size === 2) {
        const [a, b] = [...doigts.values()];
        vue.k = Math.min(
          6,
          Math.max(0.1, (pince.k * Math.hypot(a.x - b.x, a.y - b.y)) / pince.d),
        );
        vue.x = pince.wx - ((a.x + b.x) / 2 - L / 2) / vue.k;
        vue.y = pince.wy - ((a.y + b.y) / 2 - H / 2) / vue.k;
        return dessiner();
      }
      if (tenu) {
        const [wx, wy] = versMonde(p.x, p.y);
        if (Math.hypot(wx - tenu.x, wy - tenu.y) * vue.k > 3) bouge = true;
        tenu.x = wx;
        tenu.y = wy;
        return;
      }
      if (glisse) {
        vue.x = glisse.vx - (p.x - glisse.x) / vue.k;
        vue.y = glisse.vy - (p.y - glisse.y) / vue.k;
        bouge =
          bouge || Math.abs(p.x - glisse.x) + Math.abs(p.y - glisse.y) > 3;
        return dessiner();
      }
      if (ev.pointerType === "mouse") {
        const h = noeudEn(p.x, p.y);
        if (h !== survol) {
          survol = h;
          canvas!.style.cursor = h ? "pointer" : "grab";
          dessiner();
        }
      }
    }
    function haut(ev: PointerEvent) {
      const p = position(ev);
      const etaitPince = !!pince;
      doigts.delete(ev.pointerId);
      if (doigts.size < 2) pince = null;
      if (!etaitPince && !bouge) choisir(noeudEn(p.x, p.y));
      if (doigts.size === 0) {
        tenu = null;
        glisse = null;
      }
    }
    function molette(ev: WheelEvent) {
      ev.preventDefault();
      touchee = true;
      const r = canvas!.getBoundingClientRect(),
        sx = ev.clientX - r.left,
        sy = ev.clientY - r.top;
      const [wx, wy] = versMonde(sx, sy);
      vue.k = Math.min(6, Math.max(0.1, vue.k * Math.exp(-ev.deltaY * 0.0015)));
      vue.x = wx - (sx - L / 2) / vue.k;
      vue.y = wy - (sy - H / 2) / vue.k;
      dessiner();
    }

    canvas.addEventListener("pointerdown", bas);
    canvas.addEventListener("pointermove", deplace);
    canvas.addEventListener("pointerup", haut);
    canvas.addEventListener("pointercancel", haut);
    canvas.addEventListener("wheel", molette, { passive: false });
    const observateur = new ResizeObserver(redimensionner);
    observateur.observe(canvas);

    redimensionner();
    for (let i = 0; i < 450; i++) pas(); // posée (refroidie) avant le premier affichage
    // Les nœuds masqués (fichiers) attendent près de leur matière, prêts à apparaître.
    for (const n of noeuds) {
      if (visible(n)) continue;
      const parent = [...n.voisins].find(visible);
      if (parent) {
        n.x = parent.x + (hasard() - 0.5) * 40;
        n.y = parent.y + (hasard() - 0.5) * 40;
      }
    }
    chaleur = 0.05;
    recentrer();
    chauffer(0.05);

    moteur.current = { choisir, recentrer, redessiner: () => chauffer(0.4) };
    return () => {
      moteur.current = null;
      observateur.disconnect();
      canvas.removeEventListener("pointerdown", bas);
      canvas.removeEventListener("pointermove", deplace);
      canvas.removeEventListener("pointerup", haut);
      canvas.removeEventListener("pointercancel", haut);
      canvas.removeEventListener("wheel", molette);
    };
  }, [noeuds, liens]);

  // Échap ferme le panneau, « / » ouvre la recherche.
  useEffect(() => {
    function touche(ev: KeyboardEvent) {
      const cible = ev.target as HTMLElement;
      if (cible.matches("input, textarea, select")) return;
      if (ev.key === "Escape") moteur.current?.choisir(null);
      if (ev.key === "/") {
        ev.preventDefault();
        document.getElementById("recherche-galaxie")?.focus();
      }
    }
    window.addEventListener("keydown", touche);
    return () => window.removeEventListener("keydown", touche);
  }, []);

  const compte = useMemo(() => {
    const c: Partial<Record<TypeNoeudGalaxie, number>> = {};
    for (const n of noeuds) c[n.type] = (c[n.type] ?? 0) + 1;
    return c;
  }, [noeuds]);

  const q = simple(question.trim());
  const resultats = q
    ? noeuds
        .filter((n) => simple(n.nom).includes(q))
        .sort(
          (a, b) =>
            Number(!simple(a.nom).startsWith(q)) -
              Number(!simple(b.nom).startsWith(q)) || b.deg - a.deg,
        )
        .slice(0, 8)
    : [];

  function aller(n: Noeud) {
    if (masques.has(n.type))
      setMasques((m) => new Set([...m].filter((t) => t !== n.type)));
    setQuestion("");
    moteur.current?.choisir(n, true);
  }

  function basculer(t: TypeNoeudGalaxie) {
    setMasques((m) => {
      const s = new Set(m);
      if (s.has(t)) s.delete(t);
      else s.add(t);
      return s;
    });
    if (choisi?.type === t) moteur.current?.choisir(null);
  }

  const voisins = choisi
    ? [...choisi.voisins].sort((a, b) => b.deg - a.deg)
    : [];
  const pourquoi = (a: Noeud, b: Noeud) =>
    liens.find((l) => (l.s === a && l.t === b) || (l.s === b && l.t === a))
      ?.pourquoi;

  return (
    <section
      aria-label="Galaxie des cours"
      className="verre bloc relative h-[calc(100dvh-13rem)] min-h-[28rem] overflow-hidden"
    >
      <canvas
        ref={canvasRef}
        role="img"
        aria-label={`Galaxie : ${compte.periode ?? 0} périodes, ${compte.matiere ?? 0} matières, ${compte.notion ?? 0} notions. Cherche un nom pour l'ouvrir.`}
        className="absolute inset-0 h-full w-full cursor-grab touch-none"
      />

      <div className="pointer-events-none absolute inset-x-3 top-3 flex flex-col gap-2">
        <div className="pointer-events-auto relative flex w-full max-w-md gap-2">
          <label htmlFor="recherche-galaxie" className="sr-only">
            Chercher dans la galaxie
          </label>
          <div className="relative min-w-0 flex-1">
            <Search
              aria-hidden
              size={16}
              className="texte-doux absolute top-1/2 left-3 -translate-y-1/2"
            />
            <input
              id="recherche-galaxie"
              type="search"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && resultats[0]) aller(resultats[0]);
                if (e.key === "Escape") setQuestion("");
              }}
              placeholder="Matière, notion, fichier…"
              autoComplete="off"
              className="champ w-full !pl-9"
            />
            {q && (
              <ul
                aria-label="Trouvés dans la galaxie"
                className="verre-fort absolute inset-x-0 top-full z-10 mt-1 flex flex-col overflow-hidden rounded-xl border border-[var(--bord-verre)] shadow-lg"
              >
                {resultats.length === 0 && (
                  <li className="texte-doux px-3 py-2 text-sm">
                    Rien de ce nom.
                  </li>
                )}
                {resultats.map((n) => (
                  <li key={n.id}>
                    <button
                      type="button"
                      onClick={() => aller(n)}
                      className="flex min-h-11 w-full items-center gap-2 px-3 text-left text-sm hover:bg-[var(--verre)]"
                    >
                      <span
                        aria-hidden
                        className="h-2.5 w-2.5 shrink-0 rounded-full"
                        style={{ background: TYPES[n.type].couleur }}
                      />
                      <span className="min-w-0 flex-1 truncate">{n.nom}</span>
                      <span className="texte-doux text-xs">
                        {NOMS_TYPE[n.type]}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
          <button
            type="button"
            className="bouton grid shrink-0 place-items-center !px-3"
            aria-label="Recentrer la galaxie"
            onClick={() => moteur.current?.recentrer()}
          >
            <Crosshair aria-hidden size={18} />
          </button>
        </div>
        <div
          role="group"
          aria-label="Afficher"
          className="pointer-events-auto -mx-3 flex gap-2 overflow-x-auto px-3 pb-1 sm:mx-0 sm:flex-wrap sm:px-0"
        >
          {(Object.keys(TYPES) as TypeNoeudGalaxie[])
            .filter((t) => compte[t])
            .map((t) => (
              <button
                key={t}
                type="button"
                aria-pressed={!masques.has(t)}
                onClick={() => basculer(t)}
                className={`puce flex items-center gap-2 !px-3 !text-sm ${masques.has(t) ? "texte-doux" : ""}`}
              >
                <span
                  aria-hidden
                  className="h-2.5 w-2.5 rounded-full"
                  style={
                    masques.has(t)
                      ? { boxShadow: `inset 0 0 0 1.5px ${TYPES[t].couleur}` }
                      : { background: TYPES[t].couleur }
                  }
                />
                {TYPES[t].nom}
                <span className="texte-doux text-xs tabular-nums">
                  {compte[t]}
                </span>
              </button>
            ))}
        </div>
      </div>

      {choisi && (
        <aside
          aria-labelledby="titre-noeud"
          className="verre-fort absolute inset-x-3 bottom-3 flex max-h-[55%] flex-col gap-3 overflow-auto rounded-2xl border border-[var(--bord-verre)] p-4 shadow-xl lg:top-3 lg:right-3 lg:left-auto lg:max-h-none lg:w-80"
        >
          <div className="flex items-start gap-2">
            <div className="min-w-0 flex-1">
              <p className="texte-doux flex items-center gap-2 text-xs font-bold tracking-widest uppercase">
                <span
                  aria-hidden
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ background: TYPES[choisi.type].couleur }}
                />
                {NOMS_TYPE[choisi.type]}
              </p>
              <h2
                id="titre-noeud"
                className="text-xl font-extrabold break-words"
              >
                {choisi.nom}
              </h2>
              {choisi.resume && (
                <p className="texte-doux text-sm">{choisi.resume}</p>
              )}
            </div>
            <button
              type="button"
              className="bouton grid shrink-0 place-items-center !px-3"
              aria-label="Fermer"
              onClick={() => moteur.current?.choisir(null)}
            >
              <X aria-hidden size={18} />
            </button>
          </div>
          <Link
            href={hrefNoeud(choisi)}
            className="bouton bouton-principal self-start"
          >
            {choisi.type === "fichier" ? "Ouvrir la fiche" : "Voir dans la base"}
          </Link>
          {voisins.length > 0 && (
            <div className="flex flex-col gap-1">
              <h3 className="texte-doux text-xs font-bold tracking-widest uppercase">
                Relié à ({voisins.length})
              </h3>
              <ul aria-label="Relié à" className="flex flex-col">
                {voisins.map((m) => (
                  <li key={m.id}>
                    <button
                      type="button"
                      onClick={() => aller(m)}
                      className="flex min-h-11 w-full items-center gap-2 rounded-xl px-2 text-left text-sm hover:bg-[var(--verre)]"
                    >
                      <span
                        aria-hidden
                        className="h-2.5 w-2.5 shrink-0 rounded-full"
                        style={{ background: TYPES[m.type].couleur }}
                      />
                      <span className="flex min-w-0 flex-1 flex-col">
                        <span className="truncate">{m.nom}</span>
                        {(pourquoi(choisi, m) ??
                          (m.type === "matiere" ? m.resume : undefined)) && (
                          <span className="texte-doux truncate text-xs">
                            {pourquoi(choisi, m) ?? m.resume}
                          </span>
                        )}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </aside>
      )}

      {noeuds.length === 0 && (
        <div className="absolute inset-0 grid place-items-center p-6 text-center">
          <p className="texte-doux max-w-sm text-sm">
            La galaxie se remplit quand l&apos;index a lu des fichiers rangés
            par matière. Appuie sur « Actualiser » dans Dossiers.
          </p>
        </div>
      )}
    </section>
  );
}

"use client";

import { Children, useEffect, useRef, useState, type ReactNode } from "react";

/**
 * Diapositives qui défilent seules dans une carte (environ toutes les 5 s).
 *
 * Accessibilité (WCAG 2.2.2, APG « Carousel ») : défilement en pause au survol et au focus ;
 * arrêté pour de bon dès qu'on choisit une diapositive (points ou toucher) ; jamais automatique
 * si le système demande moins d'animations. Au doigt, un balayage horizontal change de diapositive. Les diapositives cachées sont `inert`, donc ni lues ni
 * atteignables au clavier.
 *
 * `compact` (cartes des onglets) : un seul bouton, les points, dans le coin de la carte ; il passe à la
 * diapositive suivante. Les diapositives prennent la place disponible au lieu d'agrandir la carte.
 */
export default function Carrousel({ libelle, children, intervalle = 5000, compact = false }: { libelle: string; children: ReactNode; intervalle?: number; compact?: boolean }) {
  const slides = Children.toArray(children);
  const [i, setI] = useState(0);
  const [pause, setPause] = useState(false);
  const [manuel, setManuel] = useState(false);
  const depart = useRef<number | null>(null);

  useEffect(() => {
    const reduit = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduit || manuel || pause || slides.length < 2) return;
    const id = setInterval(() => setI((x) => (x + 1) % slides.length), intervalle);
    return () => clearInterval(id);
  }, [manuel, pause, slides.length, intervalle]);

  if (slides.length === 0) return null;
  const courant = Math.min(i, slides.length - 1);
  const aller = (n: number) => {
    setI((n + slides.length) % slides.length);
    setManuel(true);
  };
  return (
    <div
      className={compact ? "carrousel-compact" : "flex min-h-0 flex-1 flex-col gap-2"}
      role="region"
      aria-roledescription="carrousel"
      aria-label={libelle}
      onMouseEnter={() => setPause(true)}
      onMouseLeave={() => setPause(false)}
      onFocus={() => setPause(true)}
      onBlur={() => setPause(false)}
    >
      {/* Diapositives superposées dans une même case de grille : la zone prend la hauteur de la plus
          haute, rien n'est coupé. min-h-24 : elle ne s'écrase pas quand la carte est basse (HUD).
          touch-pan-y : le défilement vertical de la page reste au navigateur, l'horizontal est à nous. */}
      <div
        className={`grid flex-1 ${compact ? "min-h-0 grid-rows-[minmax(0,1fr)]" : "min-h-24"} grid-cols-[minmax(0,1fr)] touch-pan-y`}
        onPointerDown={(e) => {
          if (e.pointerType !== "mouse") depart.current = e.clientX;
        }}
        onPointerUp={(e) => {
          if (depart.current === null) return;
          const dx = e.clientX - depart.current;
          depart.current = null;
          if (Math.abs(dx) > 40) aller(courant + (dx < 0 ? 1 : -1));
          else setManuel(true); // un toucher arrête le défilement automatique, comme un clic sur un point
        }}
        onPointerCancel={() => (depart.current = null)}
      >
        {slides.map((s, n) => (
          <div
            key={n}
            role="group"
            aria-roledescription="diapositive"
            aria-label={`${n + 1} sur ${slides.length}`}
            inert={n !== courant}
            className={`carrousel-diapo col-start-1 row-start-1 ${n === courant ? "actif" : ""}`}
          >
            {s}
          </div>
        ))}
      </div>
      {compact && slides.length > 1 && (
        <button type="button" aria-label={`${libelle} : diapositive suivante`} className="carrousel-suite" onClick={() => aller(courant + 1)}>
          {slides.map((_, n) => (
            <span key={n} aria-hidden data-actif={n === courant || undefined} />
          ))}
        </button>
      )}
      {!compact && slides.length > 1 && (
        <div className="flex justify-center">
          {slides.map((_, n) => (
            <button
              key={n}
              type="button"
              aria-label={`Afficher la diapositive ${n + 1}`}
              aria-current={n === courant}
              className="carrousel-point"
              onClick={() => aller(n)}
            />
          ))}
        </div>
      )}
    </div>
  );
}

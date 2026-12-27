"use client";

import Image from "next/image";
import { LayoutGrid, Palette as IconePalette, type LucideIcon } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import { useTransitions } from "@/components/Transitions";
import { EVENEMENT_PALETTE } from "@/lib/palette";
import { usePagesVisibles } from "@/components/PagesVisibles";
import { hrefPage, normaliser } from "@/lib/pages";
import { ACCUEILS, choisirAccueil, TELEPHONE } from "@/lib/accueil";
import { appliquerMode, appliquerTheme, MODES, THEMES } from "@/lib/theme";

// Une entrée de la palette : une page à ouvrir, ou une commande (couleurs, mode clair ou sombre).
type Entree = { id: string; titre: string; autre?: string; resume: string; icone: LucideIcon; faire: () => void };

// Menu caché : palette de commandes (Ctrl+K / Cmd+K, petit bouton en haut à gauche, ou « menu » à Jarvis).
/**
 * Menu caché de Jarvis : palette de commandes ouverte par Ctrl+K / Cmd+K, par le bouton en haut
 * à gauche ou par Jarvis (« menu »).
 * Accessibilité : `<dialog>` natif en mode modal (focus piégé et Échap gérés par le navigateur),
 * champ en `combobox` avec `aria-activedescendant` (motif « combobox liste » de l'APG W3C), focus
 * rendu à l'élément d'origine à la fermeture, sauf si l'on change de page.
 */
export default function Palette() {
  const dialogue = useRef<HTMLDialogElement>(null);
  const precedent = useRef<HTMLElement | null>(null);
  const [filtre, setFiltre] = useState("");
  const [actif, setActif] = useState(0);
  const { naviguer } = useTransitions();
  const pages = usePagesVisibles();

  const f = normaliser(filtre);
  const entrees: Entree[] = [
    ...pages.map((p) => ({
      id: `palette-${p.slug || "aujourdhui"}`,
      titre: p.titre,
      autre: p.autre,
      resume: p.resume,
      icone: p.icone,
      faire: () => {
        precedent.current = null; // on change de page : pas de retour du focus
        dialogue.current?.close();
        naviguer(hrefPage(p)); // depuis la palette : simple fondu
      },
    })),
    ...THEMES.map((t) => ({
      id: `palette-theme-${t.cle}`,
      titre: `Thème ${t.cle}`,
      resume: `${t.nom} : couleurs de Jarvis, gardées dans ce navigateur.`,
      icone: IconePalette,
      faire: () => {
        appliquerTheme(t.cle);
        dialogue.current?.close();
      },
    })),
    ...MODES.map((m) => ({
      id: `palette-mode-${m.cle}`,
      titre: m.palette,
      resume: `${m.nom} : gardé dans ce navigateur, avec les couleurs choisies.`,
      icone: IconePalette,
      faire: () => {
        appliquerMode(m.cle);
        dialogue.current?.close();
      },
    })),
    ...ACCUEILS.map((x) => ({
      id: `palette-accueil-${x.cle}`,
      titre: x.palette,
      resume: `${x.nom} : visuel de la page d'accueil, gardé dans ce navigateur.`,
      icone: IconePalette,
      faire: () => {
        choisirAccueil(x.cle);
        dialogue.current?.close();
        window.location.assign("/"); // rechargement complet : l'accueil est rendu côté serveur
      },
    })),
  ];
  const liste = entrees.filter((e) => !f || normaliser(e.titre).includes(f) || normaliser(e.id).includes(f) || e.autre?.includes(f));

  // `clavier` : ouvert par Ctrl+K / Cmd+K. Sinon (bouton, Jarvis), au doigt,
  // le focus va à la fenêtre et non au champ, pour que le clavier virtuel ne cache pas la liste.
  const ouvrir = useCallback((clavier = false) => {
    const d = dialogue.current;
    if (!d || d.open) return;
    precedent.current = document.activeElement as HTMLElement | null;
    setFiltre("");
    setActif(0);
    d.showModal();
    // showModal a mis le focus sur le champ ; au doigt, on le reporte sur la fenêtre elle-même.
    if (!clavier && window.matchMedia("(pointer: coarse)").matches) d.focus();
  }, []);

  useEffect(() => {
    const clavier = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if (dialogue.current?.open) dialogue.current.close();
        else ouvrir(true);
      }
    };
    window.addEventListener("keydown", clavier);
    // Au téléphone, « menu » dit à Jarvis mène au menu en cartes.
    const parEvenement = () => (window.matchMedia(TELEPHONE).matches ? naviguer("/menu") : ouvrir());
    window.addEventListener(EVENEMENT_PALETTE, parEvenement);
    return () => {
      window.removeEventListener("keydown", clavier);
      window.removeEventListener(EVENEMENT_PALETTE, parEvenement);
    };
  }, [ouvrir, naviguer]);

  function aller(e: Entree | undefined) {
    e?.faire();
  }

  // Flèches : sélection circulaire ; Entrée : ouvrir. Échap est géré nativement par <dialog>.
  function touches(e: React.KeyboardEvent) {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const pas = e.key === "ArrowDown" ? 1 : -1;
      setActif((i) => (liste.length ? (i + pas + liste.length) % liste.length : 0));
    } else if (e.key === "Enter") {
      e.preventDefault();
      aller(liste[actif]);
    }
  }

  const idOption = (e: Entree) => e.id;

  return (
    <>
      <button
        type="button"
        onClick={() => ouvrir()}
        aria-label="Ouvrir le menu (Ctrl+K)"
        title="Menu (Ctrl+K)"
        className="fixed max-md:hidden top-[calc(0.75rem+var(--zone-haut))] left-[calc(0.75rem+var(--zone-gauche))] z-40 grid grid-cols-1 h-9 w-9 pointer-coarse:h-11 pointer-coarse:w-11 place-items-center rounded-xl border border-[var(--bord-verre)] bg-[var(--verre)] text-[var(--texte-doux)] backdrop-blur hover:text-[var(--accent)]"
      >
        <LayoutGrid aria-hidden size={18} />
      </button>

      <dialog
        ref={dialogue}
        aria-label="Menu"
        tabIndex={-1}
        className="palette verre"
        onClose={() => precedent.current?.focus()}
        onClick={(e) => e.target === dialogue.current && dialogue.current.close()}
      >
        <div className="flex flex-col gap-2 p-3">
          {/* Marque, discrète : le logo de Jarvis en tête du menu. */}
          <p className="texte-doux flex items-center gap-2 px-1 text-xs font-semibold tracking-wide uppercase">
            <Image src="/brand/jarvis-logo-64.png" unoptimized alt="" width={20} height={20} />
            Jarvis
          </p>
          <input
            className="champ"
            role="combobox"
            aria-expanded="true"
            aria-controls="palette-liste"
            aria-activedescendant={liste[actif] ? idOption(liste[actif]) : undefined}
            aria-label="Aller à la page"
            placeholder="Aller à… (Santé, Pilote, Bilan…)"
            autoFocus
            value={filtre}
            onChange={(e) => {
              setFiltre(e.target.value);
              setActif(0);
            }}
            onKeyDown={touches}
          />
          <ul id="palette-liste" role="listbox" aria-label="Pages" className="flex max-h-[60dvh] flex-col gap-1 overflow-y-auto">
            {liste.map((p, i) => {
              const Icone = p.icone;
              return (
                <li
                  key={p.id}
                  id={idOption(p)}
                  role="option"
                  aria-selected={i === actif}
                  onMouseMove={() => setActif(i)}
                  onClick={() => aller(p)}
                  className={`flex cursor-pointer items-center gap-3 rounded-xl px-3 py-2 ${i === actif ? "bg-[var(--verre-fort)]" : ""}`}
                >
                  <span className="pastille shrink-0" aria-hidden>
                    <Icone size={16} />
                  </span>
                  <span className="min-w-0">
                    <span className="block font-semibold">{p.titre}</span>
                    <span className="texte-doux block truncate text-xs">{p.resume}</span>
                  </span>
                </li>
              );
            })}
            {liste.length === 0 && <li className="texte-doux px-3 py-2 text-sm">Aucune page ne correspond.</li>}
          </ul>
          <p className="texte-doux px-1 text-xs pointer-coarse:hidden">↑ ↓ pour choisir · Entrée pour ouvrir · Échap pour fermer</p>
        </div>
      </dialog>
    </>
  );
}

import "./globals.css";

import { GeistMono } from "geist/font/mono";
import { GeistSans } from "geist/font/sans";

import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";

import BarreOnglets from "@/components/BarreOnglets";
import ErreursNavigateur from "@/components/ErreursNavigateur";
import HorsLigne from "@/components/HorsLigne";
import { PagesVisibles } from "@/components/PagesVisibles";
import Palette from "@/components/Palette";
import Transitions from "@/components/Transitions";
import { pagesMasquees } from "@/lib/api";
import { SCRIPT_THEME } from "@/lib/theme";

export const metadata: Metadata = {
  title: "Jarvis",
  description: "Ton tableau de bord personnel et ton compagnon.",
  // Ouvert depuis l'écran d'accueil de l'iPhone ou de l'iPad : plein écran, sans barre Safari.
  // Barre d'état « default » : iOS la colore avec themeColor (recalé sur le mode choisi par lib/theme.ts) ;
  // « black-translucent » garderait un texte blanc, illisible en thème clair.
  appleWebApp: { capable: true, title: "Jarvis", statusBarStyle: "default" },
  formatDetection: { telephone: false },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  // Le clavier iOS réduit la page au lieu de la recouvrir : le champ en cours reste visible.
  interactiveWidget: "resizes-content",
  themeColor: [
    { media: "(prefers-color-scheme: dark)", color: "#0e0e10" },
    { media: "(prefers-color-scheme: light)", color: "#f7f5f2" },
  ],
};

export default async function RootLayout({ children }: { children: ReactNode }) {
  const masquees = await pagesMasquees();
  return (
    <html lang="fr" className={`${GeistSans.variable} ${GeistMono.variable}`} suppressHydrationWarning>
      <head>
        {/* Contenu constant écrit par Jarvis (aucune donnée utilisateur) : choix du thème avant l'affichage. */}
        <script dangerouslySetInnerHTML={{ __html: SCRIPT_THEME }} />
        {/* Notes écrites quand le PC était éteint (page hors ligne), envoyées par <HorsLigne />. */}
        <script src="/notes-en-attente.js" defer />
        <script src="/seances-en-attente.js" defer />
      </head>
      <body>
        <a href="#contenu" className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 bouton z-50">
          Aller au contenu
        </a>
        <Transitions>
          <PagesVisibles masquees={masquees}>
            <ErreursNavigateur />
            <HorsLigne />
            <Palette />
            {/* Marges égales à gauche et à droite : le cercle reste au centre exact de l'écran. */}
            <main id="contenu" className="page min-h-dvh w-full">
              {children}
            </main>
            <BarreOnglets />
            {/* Jarvis de développement (scripts/dev.sh) : impossible de le confondre avec le vrai. */}
            {process.env.JARVIS_ENV === "dev" && (
              <div className="pointer-events-none fixed top-2 right-2 z-50 rounded-full bg-[var(--attention)] px-3 py-1 text-xs font-bold text-black">
                DEV
              </div>
            )}
          </PagesVisibles>
        </Transitions>
      </body>
    </html>
  );
}

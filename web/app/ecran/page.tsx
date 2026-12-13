import type { Metadata } from "next";

import EcranVue from "@/components/EcranVue";

export const metadata: Metadata = { title: "Jarvis · écran" };

/** Bande du ScreenPad (1920 × 515) : scripts/ecran.sh l'ouvre dans une fenêtre à part, sous l'écran principal. */
export default function PageEcran() {
  return <EcranVue />;
}

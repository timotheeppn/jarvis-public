import type { Metadata } from "next";

import EcranVue from "@/components/EcranVue";

export const metadata: Metadata = { title: "Jarvis · écran" };

/** Bande du ScreenPad, ouverte par l'appli scripts/screenpad.py sur l'écran tactile du bas. */
export default function PageEcran() {
  return <EcranVue />;
}

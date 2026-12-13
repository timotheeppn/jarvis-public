"use client";

import { createContext, useContext, type ReactNode } from "react";

import { PAGES } from "@/lib/pages";

/**
 * Pages cachées (réglage `JARVIS_PAGES_MASQUEES`, lu par le layout) transmises aux composants
 * navigateur : menu (palette) et barre d'onglets n'affichent que les pages visibles. Une page
 * cachée reste joignable par son adresse.
 */
const Masquees = createContext<string[]>([]);

export function PagesVisibles({ masquees, children }: { masquees: string[]; children: ReactNode }) {
  return <Masquees.Provider value={masquees}>{children}</Masquees.Provider>;
}

export function usePagesVisibles() {
  const masquees = useContext(Masquees);
  return PAGES.filter((p) => !masquees.includes(p.slug));
}

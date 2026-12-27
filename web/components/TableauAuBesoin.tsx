"use client";

import dynamic from "next/dynamic";

/** Tableau de bord chargé seulement quand il est choisi : sans cela, son code (minuteur, tâches)
 * partait avec tous les accueils. Next ne sépare le code que depuis un composant client. */
export default dynamic(() => import("@/components/TableauDeBord"));

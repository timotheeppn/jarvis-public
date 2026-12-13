"use client";

import { ChevronDown } from "lucide-react";
import { useRouter } from "next/navigation";

/**
 * Titre de l'accueil (« Aujourd'hui » ou « Ma journée ») qui sert aussi à changer de jour : un
 * clic ouvre le calendrier du système. Le champ date, transparent, couvre le titre : sur iPhone
 * et iPad, le toucher l'ouvre directement ; sur ordinateur, `showPicker` fait de même.
 */
export default function TitreJour({
  titre,
  date,
}: {
  titre: string;
  date: string;
}) {
  const router = useRouter();
  const aujourdhui = () => {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  };
  return (
    // Le champ est à côté du titre (pas dedans) : le titre garde son nom accessible.
    <div className="relative">
      <h1 className="inline-flex min-h-11 items-center gap-1.5 text-xl font-extrabold tracking-tight">
        {titre}
        <ChevronDown size={18} className="texte-doux" aria-hidden />
      </h1>
      <input
        type="date"
        aria-label="Choisir le jour"
        value={date}
        className="absolute inset-0 h-full w-full cursor-pointer opacity-0"
        onClick={(e) => {
          try {
            e.currentTarget.showPicker();
          } catch {
            // Navigateur sans showPicker : le clic sur le champ suffit.
          }
        }}
        onChange={(e) => {
          const v = e.target.value;
          if (!v) return;
          router.push(v === aujourdhui() ? "/" : `/?date=${v}`);
        }}
      />
    </div>
  );
}

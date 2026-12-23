import type { MetadataRoute } from "next";

/**
 * Manifeste web : Jarvis s'installe comme une app (Safari → Partager → « Sur l'écran d'accueil »)
 * et s'ouvre en plein écran, sans barre d'adresse. Le service worker (public/sw.js) ne garde que
 * la page « Jarvis est éteint », montrée quand le PC ne répond pas.
 */
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Jarvis",
    short_name: "Jarvis",
    description: "Ton tableau de bord personnel et ton compagnon.",
    lang: "fr",
    start_url: "/",
    scope: "/",
    display: "standalone",
    background_color: "#fafafa",
    theme_color: "#fafafa",
    icons: [
      { src: "/icones/icone-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icones/icone-512.png", sizes: "512x512", type: "image/png" },
    ],
  };
}

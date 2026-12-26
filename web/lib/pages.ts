import {
  BarChart3,
  BookOpen,
  Bot,
  Brain,
  ClipboardCheck,
  CalendarDays,
  HeartPulse,
  Library,
  NotebookPen,
  Palette,
  Plane,
  Rocket,
  Settings,
  StickyNote,
  Sun,
  Target,
  Timer,
  Wallet,
  type LucideIcon,
} from "lucide-react";

export type PageJarvis = {
  slug: string;
  titre: string;
  icone: LucideIcon;
  resume: string;
  autre?: string; // autre nom compris dans la discussion et le menu (« ouvre les logs »)
  cote?: "gauche" | "droite" | "bas"; // d'où vient la page sur l'accueil : colonne gauche ou droite de Jarvis, ou cartes du tableau de bord (vue 2, en bas) ; donne le sens de l'animation et du bouton retour
  onglet?: string; // libellé court : la page a un onglet dans la barre du bas (téléphone)
};

// Ordre = ordre du menu. Une seule source pour la palette, les cartes et Jarvis (« ouvre … »).
export const PAGES: PageJarvis[] = [
  { slug: "", onglet: "Aujourd'hui", titre: "Aujourd'hui", icone: Sun, resume: "Ta journée : champs à remplir et messages de Jarvis." },
  { slug: "note", onglet: "Note", titre: "Note du jour", icone: StickyNote, resume: "Écris en vrac : Jarvis propose tâches, idées et décisions à valider." },
  { slug: "journal", onglet: "Journal", cote: "droite", titre: "Remplir ma journée", icone: NotebookPen, resume: "Journal du jour : travail, NLH, sport, poids, sommeil." },
  { slug: "agenda", cote: "droite", titre: "Agenda", icone: CalendarDays, resume: "Le mois en grand : rendez-vous, examens, devoirs et tâches." },
  { slug: "objectifs", cote: "droite", titre: "Objectifs", icone: Target, resume: "Objectifs par domaine, tâches, date cible et avancement." },
  { slug: "concentration", cote: "gauche", titre: "Concentration", icone: Timer, resume: "Chrono, domaine travaillé et objectif du jour." },
  { slug: "projet-perso", cote: "droite", titre: "Projet perso", icone: Rocket, resume: "NLH et tes autres projets : avancée du jour, phases, pourcentage." },
  { slug: "sport", onglet: "Santé", cote: "gauche", titre: "Santé", icone: HeartPulse, resume: "Sport par catégorie, kiné, poids et sommeil." },
  { slug: "ecole", cote: "gauche", titre: "École", icone: BookOpen, resume: "Cours, notions apprises, devoirs, examens et notes." },
  { slug: "cours", cote: "bas", titre: "Base de connaissance", icone: Library, resume: "Tes fichiers de cours (dossiers, recherche, galaxie) et les pochettes de révision de Jarvis." },
  { slug: "finances", cote: "bas", titre: "Finances et projets", icone: Wallet, resume: "Projets d'épargne et quand tu les atteindras, salaire, frais fixes, livrets." },
  { slug: "pilote", cote: "bas", titre: "Pilote", icone: Plane, resume: "Programmes cadets, parcours et liens utiles." },
  { slug: "revue", cote: "bas", titre: "Revue du dimanche", icone: ClipboardCheck, resume: "Bilan de la semaine, mode P.A.C.E. et 3 priorités pour la suivante." },
  { slug: "bilan", cote: "bas", titre: "Bilan", icone: BarChart3, resume: "Résumé de la semaine et du mois, courbes et tendances." },
  { slug: "memoire", cote: "bas", titre: "Ce que Jarvis sait", icone: Brain, resume: "Ce qu'il sait de toi, tes règles, ses méthodes et tes documents : à corriger ou effacer." },
  { slug: "automatisations", cote: "bas", titre: "Automatisations", icone: Bot, resume: "Ce que Jarvis fait seul et ce que tu veux lui ajouter." },
  { slug: "personnalisation", cote: "bas", titre: "Personnalisation", icone: Palette, resume: "Accueil, mode clair ou sombre et couleurs de Jarvis." },
  { slug: "systeme", autre: "logs", cote: "bas", titre: "Système", icone: Settings, resume: "Base, sauvegardes, versions et logs à copier pour Claude." },
];

// Comparaison souple : sans accents, sans majuscules, ponctuation réduite à des espaces.
export const normaliser = (s: string) =>
  s
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();

export const hrefPage = (p: PageJarvis) => `/${p.slug}`;


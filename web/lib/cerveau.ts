// Types de l'API du second cerveau (/api/v1/cerveau), séparés de types.ts pour rester isolés.

export type TypeProposition =
  | "tache"
  | "rdv"
  | "decision"
  | "idee"
  | "appris"
  | "seance"
  | "mesure"
  | "inconnu";

/** Séance : catégorie et exercices. Mesure : champ du journal et valeur. */
export type Details = {
  categorie?: string;
  exercices?: string | null;
  champ?: "poids_kg" | "lever" | "coucher" | "sommeil_min" | "ecran_min";
  valeur?: number | string;
};

export type Proposition = {
  id: number;
  bloc_id: number;
  date_note: string;
  type: TypeProposition;
  axe: "etudes" | "aviation" | "corps" | "perso" | null;
  projet: string | null;
  titre: string;
  echeance: string | null;
  duree_min: number | null;
  priorite: number | null;
  fait: boolean;
  genre: "devoir" | "examen" | null; // préfixes « Devoir: » / « Examen: » : page École
  objectif_id: number | null; // « #mot » dans la note, ou choisi à la validation
  heure: string | null; // HH:MM, rendez-vous
  heure_fin: string | null;
  details: Details | null;
  origine: "note" | "claude";
  statut: "proposee" | "validee" | "refusee";
  destination_table: string | null;
  destination_id: number | null;
  action_id: number | null;
};

export type EtatNote = {
  date: string;
  texte: string;
  morceaux: { id: number; texte: string; source: string; ajoute_le: string }[];
  blocs: { id: number; ordre: number; texte: string; statut: string }[];
  propositions: Proposition[];
  ia: boolean; // Claude disponible pour trier le texte libre
  categories_sport: string[];
  tri?: "off" | "rien" | "fait" | "echec";
  action_id?: number | null;
};

export const LIBELLES_TYPE: Record<TypeProposition, string> = {
  tache: "Tâche",
  rdv: "Rendez-vous",
  decision: "Décision",
  idee: "Idée",
  appris: "Appris",
  seance: "Séance",
  mesure: "Journal",
  inconnu: "À qualifier",
};

export const LIBELLES_AXE: Record<string, string> = {
  etudes: "Études",
  aviation: "Aviation",
  corps: "Corps",
  perso: "Perso",
};

export const LIBELLES_GENRE = { devoir: "Devoir", examen: "Examen" } as const;

/** Où est allée une proposition validée, en clair. */
export function destination(
  p: Proposition,
  objectifs: { id: number; titre: string }[],
): string {
  if (p.destination_table === "projet_todo")
    return "ajoutée à la to-do du projet";
  if (p.destination_table === "rendez_vous") return "ajouté à l'agenda";
  if (p.destination_table === "journal_seances")
    return "ajoutée à la page Santé";
  if (p.destination_table === "journal_quotidien")
    return "notée dans le journal";
  if (p.destination_table !== "taches") return "";
  if (p.genre) return "ajouté à la page École";
  const o = objectifs.find((x) => x.id === p.objectif_id);
  return o
    ? `rangée dans l'objectif « ${o.titre} »`
    : "ajoutée aux tâches (page Objectifs)";
}

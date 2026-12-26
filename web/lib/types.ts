export type Niveau = "alerte" | "attention" | "info";

export type MessageJarvis = {
  code: string;
  niveau: Niveau;
  texte: string;
  page: string;
};

export type Seance = { categorie: string; duree_min: number | null; notes: string | null };

export type Journal = {
  date_entry: string;
  travail_redige: string | null;
  notions: string | null;
  focus_min: number | null;
  poids_kg: number | null;
  nlh_avancement: string | null;
  nlh_pct: number | null;
  coucher: string | null;
  lever: string | null;
  sommeil_min: number | null;
  ecran_min?: number | null;
  sans_sport?: number; // 1 : « pas de sport aujourd'hui » déclaré
  seances: Seance[];
};

export type Aujourdhui = {
  date: string;
  journal: Journal | null;
  progression: { fait: number; total: number };
  champs: { cle: string; libelle: string; rempli: boolean }[];
  messages: MessageJarvis[];
};

export type Config = { categories_sport: string[]; champs_attendus: Record<string, string> };

export type EtatObjectif = "ok" | "retard" | "depasse";

export type Objectif = {
  id: number;
  titre: string;
  domaine: string;
  statut: "actif" | "en_pause" | "termine" | "abandonne";
  date_cible: string | null;
  description: string | null;
  nb_taches: number;
  nb_faites: number;
  avancement: number; // 0..1
  temps_ecoule: number | null;
  etat: EtatObjectif;
  mesure: MesureObjectif | null;
};

export type MesureObjectif = {
  code: "seances_semaine" | "sommeil_nuit" | "concentration_jour" | "ecran_jour";
  libelle: string;
  unite: string;
  sens: "min" | "max";
  cible: number;
  valeur: number | null;
  avancement: number;
  serie: { date: string; valeur: number | null }[];
};

export type ListeObjectifs = { domaines: Record<string, string>; objectifs: Objectif[] };

export type Tache = {
  id: number;
  titre: string;
  statut: "todo" | "en_cours" | "fait" | "annule";
  date_echeance: string | null;
  priorite?: number; // 1 (urgent) à 3
  genre?: "devoir" | "examen" | null; // école : devoir ou examen
  important?: boolean; // son retard mérite une alerte (devoir, examen, P1 ; jamais une révision)
  cours?: string | null; // code de l'UV
};

export type SessionConcentration = {
  id: number;
  date: string;
  debut: string;
  heure_debut: string;
  heure_fin: string | null;
  duree_min: number | null;
  domaine: string | null;
  objectif_id: number | null;
  ecoule_s?: number;
};

export type EtatConcentration = {
  date: string;
  active: SessionConcentration | null;
  en_pause: SessionConcentration | null;
  sessions: SessionConcentration[];
  total_min: number;
};

/** Minutes de concentration par jour (journal), jours sans saisie = 0. */
export type CourbeConcentration = {
  points: { date: string; minutes: number }[];
  total_min: number;
  moyenne_min: number;
  jours_actifs: number;
};

export type PhaseMinuteur = "inactif" | "travail" | "pause" | "pret" | "suspendu";

export type EtatMinuteur = {
  phase: PhaseMinuteur;
  phase_suspendue: "travail" | "pause" | null;
  duree_phase_s: number | null;
  reste_s: number | null;
  fin_phase: string | null;
  travail_min: number;
  pause_min: number;
  pause_longue: boolean;
  cycles: number;
  domaine: string | null;
  objectif_id: number | null;
  evenements: ("fin-travail" | "fin-pause")[];
};

export type ReponseMinuteur = { minuteur: EtatMinuteur; concentration: EtatConcentration };

export type Resume = {
  jours_saisis: number;
  sport_min: number;
  seances: number;
  kine: number;
  par_categorie: Record<string, number>;
  focus_min: number;
  sommeil_moy_min: number | null;
  poids_dernier: number | null;
  poids_variation: number | null;
  nlh_pct: number | null;
  notions: number;
};

export type SeanceJour = { id: number; date_entry: string; categorie: string; duree_min: number | null; notes: string | null };

export type TableauSport = {
  date: string;
  categories: string[];
  kine: string;
  semaine: Resume;
  mois: Resume;
  courbe: { date: string; poids_kg: number | null; sommeil_min: number | null }[];
  pesees: { date: string; poids_kg: number }[];
  seances: SeanceJour[];
};

export type MesureSante = {
  cle: string;
  nom: string;
  unite: string;
  decimales: number;
  derniere: { date: string; valeur: number; source: string };
  mois: { periode: string; valeur: number; jours: number }[];
  annees: { periode: string; valeur: number; jours: number }[];
};

export type LienProjet = { id: number; projet: string; titre: string; url: string; ordre: number };
export type NoteProjet = { id: number; projet: string; date_note: string; texte: string };
type TacheProjet = { id: number; libelle: string; fait: number };
export type PhaseProjet = { id: number; titre: string; total: number; faites: number; taches: TacheProjet[] };
export type ProjetPerso = {
  id: number;
  titre: string;
  description: string | null;
  statut: string;
  objectif_id: number | null;
  total: number;
  faites: number;
  phases: PhaseProjet[];
  liens: LienProjet[];
  notes: NoteProjet[];
};
export type TableauProjets = {
  nlh: {
    avancement_jour: string | null;
    pct_jour: number | null;
    pct_actuel: number | null;
    historique: { date: string; pct: number | null; avancement: string | null }[];
    liens: LienProjet[];
    notes: NoteProjet[];
    todo: TodoProjet[];
  };
  projets: ProjetPerso[];
};

export type EtapePilote = { id: number; programme_id: number | null; titre: string; fait: number; echeance: string | null };
export type ProgrammePilote = {
  id: number;
  nom: string;
  organisme: string | null;
  pays: string | null;
  url: string | null;
  statut: string;
  ouverture: string | null;
  date_limite: string | null;
  financement: string | null;
  langue: string | null;
  conditions: string | null;
  notes: string | null;
  nb_etapes: number;
  nb_faites: number;
  etapes: EtapePilote[];
  jours_restants: number | null;
  proche: boolean;
};
export type LienPilote = { id: number; titre: string; url: string | null; categorie: string; notes: string | null };
export type TableauPilote = {
  statuts: string[];
  statuts_clos: string[];
  categories_liens: string[];
  proche_j: number;
  programmes: ProgrammePilote[];
  parcours: EtapePilote[];
  liens: LienPilote[];
  resume: { programmes: number; actifs: number; parcours_fait: number; parcours_total: number };
};

export type CoursEcole = { id: number; semestre: string; code: string; intitule: string; credits: number | null; note: string | null; en_cours: number };
export type TravailEcole = {
  id: number;
  titre: string;
  genre: "devoir" | "examen";
  statut: string;
  date_echeance: string;
  note_obtenue: string | null;
  cours_id: number | null;
  cours_code: string | null;
  cours_intitule: string | null;
  jours_restants: number | null;
};
export type PlanRevisions = {
  plan: string;
  nom: string;
  source: string | null; // lien vers le plan (artefact), https seulement
  fin: string | null;
  a_jour: boolean; // faux : les créneaux restants sont redistribués chaque matin
  uvs: { uv: string; faites_min: number; prevues_min: number }[];
  aujourdhui: { titre: string; fait: boolean }[];
  prochains: { date: string; seances: string[] }[];
  laisse: { uv: string; minutes: number }[]; // ce qui ne rentre plus avant la fin
  a_preciser: { date: string; minutes: number }[]; // chrono École sans UV connue
};
export type TableauEcole = {
  cours: CoursEcole[];
  devoirs: TravailEcole[];
  examens: TravailEcole[];
  notions: { date: string; notions: string }[];
  revisions?: PlanRevisions[];
};

export type LigneBudget = { id: number; categorie_id: number | null; nom: string; montant_centimes: number };
export type CategorieBudget = { id: number; nom: string; plafond_centimes: number; lignes: LigneBudget[]; total_centimes: number };
export type OperationBanque = { id: number; date_operation: string; montant_centimes: number; libelle: string; ignoree: number; interne: boolean };
export type TableauBudget = {
  mois: string;
  jours_restants: number;
  categories: CategorieBudget[];
  revenus_lignes: LigneBudget[];
  revenus_prevus_centimes: number;
  frais_fixes_centimes: number;
  revenus_centimes: number;
  depense_totale_centimes: number;
  epargne_centimes: number;
  /** Virements entre ses propres comptes (et vers ses livrets) : ni revenu ni dépense. */
  virements_internes_centimes: number;
  operations_banque: OperationBanque[];
};

export type ProjetEpargne = {
  id: number;
  nom: string;
  cible_centimes: number;
  date_cible: string | null;
  /** Ce qu'il faut acheter ou prévoir. */
  description: string | null;
  mis_de_cote_centimes: number;
  /** Part prise sur les livrets au-dessus du seuil (plan d'épargne). */
  pris_sur_livrets_centimes: number;
  /** Mis de côté + pris sur les livrets. */
  couvert_centimes: number;
  reste_centimes: number;
  par_mois_centimes: number | null;
  mois_restants: number | null;
  mois_pour_atteindre: number | null;
  atteint_le: string | null;
  en_retard: boolean;
  /** En plus de la capacité mensuelle pour tenir la date (0 si elle est tenue). */
  manque_par_mois_centimes: number;
  /** Où ranger cet argent selon le temps avant d'en avoir besoin ; null si atteint. */
  placement: string | null;
  mouvements: { id: number; jour: string; montant_centimes: number; note: string | null }[];
};
export type EtatEpargne = {
  revenus_mensuels_centimes: number;
  source_revenus: string;
  frais_fixes_centimes: number;
  /** Revenus − frais fixes, avant la limite d'épargne possible. */
  reste_apres_frais_centimes: number;
  /** Épargne possible par mois ; null : pas de limite. */
  epargne_max_centimes: number | null;
  capacite_mensuelle_centimes: number;
  livrets: { id: number; nom: string; solde_centimes: number; maj_le: string }[];
  total_livrets_centimes: number;
  projets: ProjetEpargne[];
  total_projets_centimes: number;
  effort_mensuel_centimes: number;
  plan: PlanEpargne;
};
/** Plan d'épargne calculé par règles (src/services/plan_epargne.py), sans IA. */
export type PlanEpargne = {
  seuil_centimes: number;
  livrets_connus: boolean;
  au_dessus_seuil_centimes: number;
  manque_matelas_centimes: number;
  mois_matelas: number | null;
  libre_centimes: number;
  /** Ce qu'il faut verser ce mois-ci, et où. */
  ce_mois_ci: { nom: string; centimes: number }[];
  faisable: boolean;
  tout_atteint_le: string | null;
  messages: { niveau: "ok" | "attention" | "alerte" | "info"; texte: string }[];
};

export type EtatBanque = {
  configuree: boolean;
  connexions: { id: number; banque: string; pays: string; valide_jusqua: string | null; releve_le: string | null; erreur: string | null }[];
  comptes: { id: number; nom: string; iban_fin: string | null; devise: string; solde_centimes: number | null; solde_le: string | null; banque: string | null }[];
};

export type PointBilan = { date: string; focus_min: number; sport_min: number; sommeil_min: number | null; poids_kg: number | null };
export type TotauxBilan = { focus_min: number; sport_min: number; jours_sport: number; sommeil_moy_min: number | null; poids_debut: number | null; poids_fin: number | null };
/** Suivis libres : champs créés par Tim (src/services/suivis.py). `saisie` : valeur du jour, "" si vide. */
export type GenreSuivi = "nombre" | "duree" | "oui_non" | "texte";
export type Suivi = { id: number; nom: string; genre: GenreSuivi; unite: string | null; saisie: string };
export type SuivisDuJour = { date: string; suivis: Suivi[] };
export type SerieSuivi = Omit<Suivi, "saisie"> & { serie: { date: string; valeur: number | null; texte: string | null }[] };

/** Page Automatisations (src/services/routines.py et apprentissage.py). */
export type Routine = { id: number; nom: string; quand: string; etapes: string[]; active: boolean; derniere_le: string | null; dernier_compte: string | null };
export type Methode = { id: number; titre: string; quand: string; faire: string; statut: "proposee" | "active" };
export type Demande = { id: number; titre: string; genre: "evolution" | "correctif"; besoin: string; cree_le: string; faite: boolean; texte: string };
export type EtatAutomatisations = { routines: Routine[]; demandes: Demande[] };
export type Fait = { id: number; texte: string; statut: "proposee" | "active" };
export type Reglage = { cle: string; nom: string; genre: "heure" | "jours" | "minutes"; valeur: string; defaut: string };
/** Page « Ce que Jarvis sait » (src/api/routes/memoire.py). */
export type EtatMemoire = {
  faits: Fait[];
  methodes: Methode[];
  proposees: RegleProposee[];
  reglages: Reglage[];
  regles: { code: string; nom: string; quand: string; alors: string }[]; // src/cerveau/regles.py
  documents: { titre: string; texte: string }[];
};

export type Bilan = {
  periode: "semaine" | "mois";
  jours: number;
  debut: string;
  fin: string;
  serie: PointBilan[];
  suivis: SerieSuivi[];
  totaux: TotauxBilan;
  precedent: TotauxBilan;
  objectifs: { actifs: number; en_retard: number; depasses: number; avancement_moyen: number | null; liste: { id: number; titre: string; avancement: number; etat: string }[] };
  budget: { mois: string; depense_totale_centimes: number; frais_fixes_centimes: number; epargne_centimes: number; revenus_centimes: number; projets: { nom: string; cible_centimes: number; couvert_centimes: number; atteint_le: string | null }[] };
};

export type EtatSysteme = {
  base: { fichier: string; taille_ko: number; version: number; version_attendue: number; integrite: string };
  compteurs: { table: string; libelle: string; lignes: number }[];
  sauvegardes: { dossier: string; liste: { nom: string; taille_ko: number }[] };
  fuseau: string;
  python: string;
  sqlite: string;
  nouvelle?: { nom: string; taille_ko: number };
};

export type TodoProjet = { id: number; section: string; ordre: number; libelle: string; fait: number };

export type CartesAccueil = {
  concentration: { aujourdhui_min: number; moyenne_7j_min: number; ecart_min: number; serie_14j: number[] };
  sport: { phrases: string[]; seances_7j: number | null; courbe: { date: string; poids_kg: number | null; sommeil_min: number | null }[] };
  devoirs: { important: boolean; id: number; titre: string; genre: string | null; date: string; cours: string | null; jours_restants: number }[];
  nlh_todo: { faites: number; total: number; prochaines: TodoProjet[] };
};

/** Prévisions d'une ville (GET /meteo), le premier jour est aujourd'hui. */
export type MeteoVille = {
  ville: string;
  jours: { date: string; ciel: string; min: number; max: number; pluie_pct: number | null }[];
};

/** Rendez-vous de l'agenda (Radicale) : heures locales `AAAA-MM-JJTHH:MM`, ou dates `AAAA-MM-JJ` pour
 * un jour entier (fin exclue). */
export type Evenement = { uid: string; titre: string; lieu: string | null; journee: boolean; debut: string; fin: string };
export type AgendaEvenements = { actif: boolean; erreur: string | null; evenements: Evenement[] };

/** Session de travail placée par le planificateur (GET/POST /plan). */
export type Creneau = { id: number; tache_id: number; date: string; debut: string; fin: string; titre: string; statut_tache: string; priorite: number };
export type PlanJour = { date: string; creneaux: Creneau[]; erreur: string | null; modifiable: boolean };

/** Résumé de la semaine écrit par Claude (GET/POST /cerveau/resume). */
export type ResumeHebdo = {
  lundi: string;
  dimanche: string;
  etiquette: string; // « 2026-S50 »
  resume: { lundi: string; texte: string; cree_le: string } | null;
  semaines: string[];
  ia: boolean;
};

// ─── Méthode de la semaine (GET /semaine, /pilotest) ─────────────────────────

export type ModeSemaine = "nominal" | "plan_b" | "degrade" | "survie";
export type CompteurSemaine = {
  code: "sommeil" | "seances" | "pilotest" | "revision" | "projets";
  libelle: string;
  unite: "min" | "séances" | "sessions";
  valeur: number | null;
  cible: number | null;
  cible_texte: string;
  atteint: boolean;
};
export type Priorite = { texte: string; fait: boolean };
export type EtatSemaine = {
  semaine: string;
  mode: ModeSemaine;
  modes: { code: ModeSemaine; libelle: string; quand: string; cibles: CompteurSemaine[] }[];
  priorites: Priorite[];
  compteurs: CompteurSemaine[];
  revue: { semaine: string; mode: ModeSemaine; priorites: Priorite[]; faite: boolean; due: boolean; longue: boolean; bilan: BilanSemaine };
};
export type SessionPilotest = { id: number; date: string; duree_min: number | null; score: number | null; notes: string | null };
export type ListePilotest = { sessions: SessionPilotest[]; scores: { date: string; score: number }[] };
export type BilanSemaine = { semaine: string; mode: ModeSemaine; priorites: Priorite[]; compteurs: CompteurSemaine[] };

export type NiveauLog = "ERROR" | "WARNING" | "INFO";
export type EntreeLog = { date: string; niveau: NiveauLog | "DEBUG" | "CRITICAL"; source: string; message: string; trace: string };
/** Commande à copier depuis l'ordinateur de développement (Système, onglet Logs). */
export type CommandeUtile = { titre: string; commande: string };
export type JournalLogs = { fichier: string; entrees: EntreeLog[]; commandes?: CommandeUtile[] };

/** Sortie d'une commande lancée sur le PC de Jarvis (page Système, lecture seule). */
export type SortieCommande = { commande: string; sortie: string; ok: boolean };
export type EtatMachine = {
  machine: string;
  charge: number[];
  memoire_mo: { total: number | null; libre: number | null };
  disque_go: { total: number; libre: number };
  services: SortieCommande;
  ports: SortieCommande;
  processus: SortieCommande;
};

// ─── Savoirs (fichiers de cours indexés, lecture seule) ──────────────
export type GenreSavoir = "pdf" | "image" | "code" | "texte" | "document" | "presentation" | "tableur" | "autre";
export type FichierSavoir = {
  id: number;
  racine: number; // numéro du dossier réglé (JARVIS_SAVOIRS_DOSSIERS)
  chemin: string;
  dossier: string;
  nom: string;
  extension: string;
  genre: GenreSavoir;
  periode: string | null;
  matiere: string | null;
  taille: number;
  modifie_le: string;
  extrait?: string; // recherche : mots trouvés entre \u0002 et \u0003
};
export type RacineSavoirs = { numero: number; nom: string; present: boolean; nb: number; parcouru_le: string | null };
export type EtatSavoirs = {
  racines: RacineSavoirs[];
  total: number;
  en_cours: boolean;
  traites: number;
  bilan: { ajoutes: number; modifies: number; supprimes: number; absentes: string[]; fin: string | null } | null;
  lecture_pdf: boolean;
};
export type DossierSavoirs = { nom: string; racine: number; dossier: string; nb: number };
export type TableauSavoirs = {
  etat: EtatSavoirs;
  racine: number | null;
  dossier: string;
  fil: { nom: string; dossier: string }[];
  dossiers: DossierSavoirs[];
  fichiers: FichierSavoir[];
};
export type FicheSavoir = FichierSavoir & {
  apercu: string | null;
  ouvrable: boolean;
  relies: { dossier: FichierSavoir[]; matiere: FichierSavoir[]; sujet: FichierSavoir[]; mots_cles: string[] };
};

// Galaxie des cours : périodes, matières, notions et fichiers récents, et leurs liens.
export type TypeNoeudGalaxie = "periode" | "matiere" | "notion" | "fichier";
export type NoeudGalaxie = { id: string; nom: string; type: TypeNoeudGalaxie; resume?: string; nb?: number; fichier?: number };
export type LienGalaxie = { s: string; t: string; rel: "arbre" | "matiere" | "notion" | "fichier"; pourquoi?: string };
export type Galaxie = { noeuds: NoeudGalaxie[]; liens: LienGalaxie[] };

// Pochettes de révision (vue de la Base de connaissance) rassemblées par Jarvis (src/services/pochettes.py).
export type ElementPochette = { genre: "fichier" | "note" | "tache"; ref: string; titre: string; detail: string | null };
export type Pochette = { id: number; titre: string; matiere_cle: string | null; cree_le: string; elements: ElementPochette[] };
export type TableauEchanges = { coffre: string; pochettes: Pochette[] };

/** Règle déduite des habitudes, en attente d'accord (src/services/habitudes.py). */
export type RegleProposee = { id: number; regle: string; actuelle: string; raison: string };

/** Semaines face aux cibles et ce que Jarvis en déduit (src/services/tendances.py). */
export type Tendances = {
  semaines: { semaine: string; vide: boolean; compteurs: { code: string; nom: string; fait: string; cible: string; atteint: boolean }[] }[]; // la dernière est en cours
  constats: string[];
  correction: string | null;
  habitudes: string[];
  proposees: RegleProposee[];
};

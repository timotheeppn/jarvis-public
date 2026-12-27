# Note du jour — antisèche

Page `/note` (première carte du menu sur téléphone, ou Ctrl+K). On écrit en vrac, Jarvis découpe la note en blocs et
propose des tâches, séances, mesures, décisions, idées et choses apprises. **Rien n'est écrit
ailleurs sans ta validation**, et chaque validation peut être annulée.

La syntaxe ci-dessous est lue sans IA. **Le reste, Claude le trie** (voir « Claude trie la note ») :
on peut donc écrire en phrases normales.

## Ce que Jarvis reconnaît

| Tu écris | Jarvis comprend |
|---|---|
| `- [ ] réviser le TD 3` | tâche à faire |
| `- [x] payer le loyer` | tâche déjà faite (écrite comme faite) |
| `- [-] cinéma` | tâche annulée : ignorée |
| `À faire: …` · `TODO: …` · `Tâche: …` | tâche |
| `Devoir: DM de MT90 vendredi` | devoir (page École), date obligatoire |
| `Examen: partiel AI03 le 12/01` | examen (page École), date obligatoire |
| `Décision: …` | décision |
| `Idée: …` | idée |
| `Appris: …` | chose apprise |
| `@etudes` `@aviation` `@corps` `@perso` | axe |
| `+NLH` | projet (la tâche va dans la to-do du projet) |
| `#permis` | objectif dont le titre contient « permis » (sans accents ni majuscules) ; introuvable : la marque reste dans le titre |
| `~2h` · `~1h30` · `90m` · `20 min` · `1h30` · `(45 min)` | durée estimée |
| `!!!` · `!!` · `!3` · `!4` | priorité 1 (urgent), 2, 3, 4 |

Casse et accents indifférents : `idee:`, `DÉCISION :`, `@études` marchent aussi.

### Dates (relatives au jour de la note)

| Tu écris | Échéance (note du vendredi 4 décembre 2026) |
|---|---|
| `aujourd'hui` · `demain` · `après-demain` | 4, 5, 6 décembre |
| `lundi` … `dimanche` | le prochain, jamais le jour même : `vendredi` = 11 décembre |
| `lundi prochain` | le lundi de la semaine suivante : 7 décembre |
| `dans 3 jours` · `dans 2 semaines` · `dans une semaine` | 7, 18, 11 décembre |
| `avant vendredi` · `pour demain` · `d'ici lundi` | le mot de liaison part avec la date |
| `le 12/01` · `12 janvier` · `1er mars 2027` · `3/2/2027` | prochaine occurrence (passe à l'année suivante si déjà passée) |
| `2026-12-12` | date exacte |

Une heure de rendez-vous n'est pas une durée : `rdv à 14h30` reste dans le titre.

**La nuit** (note écrite entre minuit et 5 h), la journée d'avant n'est pas finie : `demain` est le
jour qui commence, `aujourd'hui` la veille (règle R-NUIT). À 0 h 30 le vendredi, `demain kiné à
11h` donne un rendez-vous le vendredi, pas le samedi.

### Créneaux à heure fixe

Une ligne faite **seulement** de créneaux devient des rendez-vous, sans attendre Claude (règles
R-CRENEAU et R-ENCHAINEMENT) :

| Tu écris | Jarvis propose |
|---|---|
| `demain j'ai cours de AI05 de 8 à 11h puis kiné à 11h` | rdv « Cours AI05 » 08:00–11:00 et rdv « Kiné » 11:00 |
| `TD MT90 14h-16h et réunion projet à 17h` | rdv « TD MT90 » 14:00–16:00 et rdv « Réunion projet » 17:00 |
| `médecin à 9h30` | rdv « Médecin » 09:30 |

Sujets reconnus : cours, TD, TP, amphi, partiel, examen (le code du cours va dans le titre) ;
kiné, médecin, dentiste, ostéo, ophtalmo, psy… ; rdv, réunion, entretien, visio. « puis »,
« ensuite », « et », « avant », « après », la virgule séparent les créneaux. Sans date, le créneau
est pour le jour de la note. Une ligne mêlée (`kiné à 11h, j'ai bien dormi`) part chez Claude.

## Blocs

- Une ligne vide sépare deux blocs. Chaque ajout commence un nouveau bloc.
- Les éléments de liste qui se suivent forment un bloc.
- Une ligne qui finit par « : » suivie d'une liste forme un bloc avec elle, et donne son type et
  ses marques à chaque élément :

  ```
  À faire @perso :
  - appeler le garage demain
  - payer la cantine !!
  ```
- Une ligne indentée sous un élément le continue.
- Un titre `# …` range la note, il ne propose rien.
- Le texte libre d'un bloc donne une proposition **« À qualifier »** : tu choisis son type avant
  de valider (à l'étape 2, l'IA le fera pour toi).

## Claude trie la note

Les blocs qui restent « À qualifier » partent chez Claude (`claude -p`, modèle Haiku, sans outil,
en un seul appel ; quelques secondes). Il reçoit le jour de la note, un calendrier, tes objectifs,
projets en cours, cours et catégories de séance, puis propose :

| Tu écris | Claude propose |
|---|---|
| `ce matin street workout 45 min : 4x10 pompes, 3x1 min gainage` | **séance** faite (catégorie, durée, exercices) |
| `hier piscine 1h` | séance rangée la veille |
| `pesée 72,4` · `levé à 7h15` · `couché vers 23h45` · `dormi 7h` · `2h d'écran` | **mesure** du journal (poids, lever, coucher, sommeil, temps d'écran) |
| `faut que j'appelle le garage avant vendredi` | tâche datée |
| `rendre le DM de MT90 mardi prochain` | devoir (page École) |
| `j'ai compris que…` | chose apprise |

Les heures se lisent aussi en toutes lettres (« midi », « 2h du matin », « minuit et quart ») ; une fourchette (« midi, midi et demi ») garde la première heure. Une mesure dont la valeur reste illisible est proposée « valeur à corriger » : « Modifier » pour la saisir. Ce que Jarvis écarte d'une réponse de Claude est noté dans Logs.

Une séance décrite est une séance **faite**. Claude reçoit aussi les règles de Jarvis, et ce
qu'il propose est rectifié s'il les enfreint : une séance à venir (avec une heure, ou pour un jour
suivant) ou une tâche à heure fixe deviennent des rendez-vous (R-SEANCE-A-VENIR, R-TACHE-A-HEURE).
Une proposition de Claude porte l'étiquette
« trié par Claude ». S'il ne répond pas, la proposition reste « À qualifier » : choisis son type à
la main ou clique sur « Demander à Claude » (deux essais automatiques par bloc, puis à la main).

Couper Claude : `JARVIS_IA=0` dans `~/.config/jarvis/secrets.env`. Programme introuvable :
`JARVIS_CLAUDE=/chemin/vers/claude`. Le texte des blocs envoyés part chez Anthropic ; le reste de
la base, non.

## Règles de Jarvis

Un petit système expert, sans IA, écrit dans `src/cerveau/regles.py` et listé dans **Système**.
Il passe avant Claude (lignes de créneaux), lui est donné en consigne, corrige ses propositions,
et guide le plan du jour :

- **R-NUIT**, **R-CRENEAU**, **R-ENCHAINEMENT**, **R-SEANCE-A-VENIR**, **R-TACHE-A-HEURE** : voir
  ci-dessus.
- **R-TRAJET** : 20 min libres avant et après un rendez-vous de santé (kiné, médecin…), au lieu
  des 10 min de battement.
- **R-CONFLIT** : un rendez-vous ajouté après le plan (note validée, Calendrier, iPhone) qui
  chevauche une session à venir fait refaire le plan du jour, à la validation et toutes les
  10 minutes. Les sessions déjà commencées restent, celles que tu as retirées ne reviennent pas.

Ajouter une règle : l'écrire dans `REGLES` (texte montré à Claude et dans Système), la coder, la
tester dans `tests/test_regles.py`.

## Retoucher avant de valider

« Modifier » sur une proposition à valider ouvre ses champs : titre, échéance, durée (en minutes),
priorité, axe et type. Les retouches sont enregistrées au moment de « Valider » ; « Fermer » les
abandonne. Le texte de la note, lui, reste tel quel.

## Où vont les tâches validées

| Tâche | Destination |
|---|---|
| `+NLH`, ou `+nom` d'un projet de la page Projet perso | to-do du projet (`projet_todo`), section « Note du jour » |
| `Devoir:` / `Examen:`, ou `@etudes` avec une date | devoir ou examen (`taches`, page École) ; rattaché au cours si son code (ex. `MT90`) est dans le titre. Sans date, la validation demande une date |
| toute autre tâche | `taches`, page **Objectifs** : dans l'objectif choisi (`#mot`, ou liste « Objectif » à la validation), sinon dans la section « Tâches » |
| séance | `journal_seances` du jour de la séance (page **Sport**) ; la ligne du journal est créée au besoin |
| mesure | `journal_quotidien` du jour concerné ; un lever ou un coucher recalcule le sommeil. Annuler remet l'ancienne valeur |

Priorité 4 devient 3 dans `taches` (qui va de 1 à 3) ; la durée est notée dans la description.
Décisions, idées et choses apprises validées restent dans `propositions` à cette étape.

## Résumé de la semaine

En haut de la page Bilan, Claude (Sonnet, `src/cerveau/resume.py`) écrit le résumé de la semaine
avec les sections En bref, Fait, Décidé, Appris, Corps, Ce qui a glissé et Semaine prochaine. Il
part uniquement des faits de la semaine : texte de la note, décisions, idées et choses apprises
validées, tâches faites, tâches en retard, échéances de la semaine suivante, journal et séances.

- **Quand** : tout seul le dimanche dès 20 h (rattrapé ensuite si le PC était éteint ; 3 essais
  si Claude ne répond pas), ou à la demande avec le bouton « Écrire / Réécrire le résumé ».
- **Où** : table `resumes_semaine`, et une copie Markdown dans Obsidian,
  `<JARVIS_OBSIDIAN>/Résumés/AAAA-Sxx.md`. Par défaut, `~/Obsidian-prep/Jarvis` en attendant le
  coffre sur ce PC ; ensuite, `JARVIS_OBSIDIAN=<coffre>/Jarvis` dans secrets.env.

## Demande à Jarvis

La barre de discussion de la page Aujourd'hui pose la question à Claude (Haiku,
`src/cerveau/question.py`), qui reçoit :

- **la mémoire de Jarvis** : note du jour, décisions, idées et choses apprises validées, journal,
  séances, résumés de semaine, tâches faites. Tout part si ça fait moins de 120 000 caractères ;
  sinon, les morceaux qui partagent des mots avec la question, puis les plus récents ;
- **l'état du moment** : tâches ouvertes (P1 à P3, échéance), rendez-vous à venir, cours de
  l'emploi du temps et plan d'aujourd'hui et de demain, objectifs, projets et cours,
  projets financiers (nom, montant visé, date, descriptif) et noms des livrets (ni soldes, ni opérations bancaires) ;
- **le coffre Obsidian** : les sections (`#`, `##`) des notes `.md` du dossier parent de
  `JARVIS_OBSIDIAN` qui partagent des mots avec la question (40 000 caractères au plus ; dossiers
  cachés et propriétés exclus) ;
- **les 3 documents de la méthode** (Boussole, Unfair Advantage, PAO, `docs/methode/README.md`) : il garde ton objectif en tête et rappelle une limite rouge franchie ;
- **les 6 derniers échanges** de la discussion.

Il peut aussi **agir** : ajouter un rendez-vous ou une tâche, créer ou compléter un projet financier (« ajoute un projet voyage, train et hôtel, 200 € pour le 15 juin » → page Finances ; sans montant, il le demande), changer le solde d'un livret (« j'ai viré 150 € vers mon Livret A », « j'ai 2 500 € sur mon LDDS ») et faire relire les comptes reliés à la banque (« actualise mes comptes »), refaire le plan d'un jour, écrire une valeur du journal (« note que je me suis levé à midi » → lever, et le sommeil est recalculé) et valider la note du jour (« valide ma note » : ce qui demande une retouche reste sur la page Note). « Fais le boulot de ma note » : il lit la note du jour et crée lui-même mesures, tâches et rendez-vous. Il ne modifie pas le programme de Jarvis : pour un bug, il corrige la donnée et note une demande pour Claude Code. Le compte rendu (« ✓ … ») s'affiche sous sa réponse.

**Suivis libres** : il crée les champs que tu inventes, sans code (`src/services/suivis.py`). « Suis mon nombre de cafés par jour » crée le suivi, « 3 cafés aujourd'hui » le remplit, « encore un café » ajoute 1, « arrête de suivre mes cafés » le cache sans rien effacer. Quatre genres : nombre (avec une unité), durée, oui/non, texte ; une valeur par jour. Ils se remplissent aussi dans la page Journal, et leurs courbes sont dans le Bilan. La note du jour, elle, ne les remplit pas encore.

**Routines** (`src/services/routines.py`, lancées par `src/cerveau/automate.py`) : « chaque dimanche à 18 h, crée la tâche revue ». Des jours, une heure, une condition facultative (pas de sport noté, tâches en retard) et 1 à 5 étapes : ajouter une tâche, poser un rappel, refaire le plan, demander quelque chose à Claude. Aucune commande sur le PC. Une routine passe une fois par jour au plus ; PC éteint à l'heure dite, elle est rattrapée le jour même, jamais les jours d'après. Les rappels sont posés à l'avance dans l'app Rappels (`src/services/rappels.py`, `docs/agenda.md`).

**Méthodes apprises** (`src/services/apprentissage.py`) : corrigé (« non, mes révisions durent toujours 45 min ») ou devant une demande répétée (relecture des 14 derniers jours de discussion à 21 h, les jours où tu lui as parlé), Jarvis propose une méthode : quand, et quoi faire. Tu l'acceptes ou la refuses, dans la discussion ou la page Automatisations. Seules les méthodes acceptées sont données à Claude ; une méthode refusée n'est pas reproposée.

**Demandes d'évolution** : ce qu'aucune action ne permet, ou un bug signalé, est noté avec un texte à copier dans Claude Code. Jarvis ne modifie jamais son propre code.

**Synchronisé avec la note du jour** : ce que tu racontes à Jarvis (ce que tu as fait, appris, tes heures de lever…) est ajouté à ta note du jour, précédé de « Dit à Jarvis : », puis trié par Claude juste après la réponse. Les questions et les simples ordres n'y vont pas. Ce que Jarvis vient d'enregistrer (mesure, tâche, rendez-vous) n'est pas reproposé : une proposition déjà présente dans le journal, les tâches ouvertes ou l'agenda (même jour, même heure) est retirée.

Il répond en citant ses sources, et dit quand tes notes ne contiennent pas la réponse. Claude
coupé ou en échec : le compagnon répond sans IA (niveau 1), comme avant.

## Garanties

- Le texte d'origine n'est jamais modifié (`notes_jour`, un morceau horodaté par ajout, avec
  l'appareil : pc, téléphone, tablette).
- Réanalyser la même note ne crée aucun doublon (empreinte sha256 par bloc). Un bloc changé est
  retraité ; ce qui avait déjà été validé ou refusé n'est pas reproposé.
- Chaque validation ou refus est noté dans `actions` ; « Annuler » supprime la ligne écrite et
  remet la proposition comme avant.

## API (`/api/v1/cerveau`, même jeton que le reste)

- `POST /notes` `{texte, source?, date?, ecrit_le?}` (`ecrit_le` : heure d'écriture d'une note gardée hors ligne) : ajoute du texte, fait trier le texte libre par Claude,
  renvoie l'état du jour avec `tri` (`off`, `rien`, `fait`, `echec`).
- `POST /notes/{date|aujourdhui}/trier` : redemande à Claude (« Demander à Claude »).
- `GET /notes/{date|aujourdhui}` : note, blocs et propositions du jour.
- `GET /propositions?statut=proposee|validee|refusee`
- `POST /propositions/{id}/valider` (corrections facultatives : type, titre, axe, projet,
  echeance, duree_min, priorite ; séance : categorie, exercices ; mesure : valeur) ·
  `POST /propositions/{id}/refuser`
- `POST /actions/{id}/annuler`

Inspiré de [second-brain](https://github.com/jonathan-is-working/second-brain) (voir `NOTICE`).

# Journal des changements

Format inspiré de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/). Chaque version publiée a sa section ; le reste est regroupé par période.

## Non publié

## 1.1.0 — 27 décembre 2026

Jarvis **planifie avec toi et apprend tes règles** : le plan suit ce que tu fais vraiment, tes habitudes deviennent des règles si tu les acceptes, et tout ce qu'il sait de toi se corrige. S'ajoutent tes propres suivis, des routines, une **pause du chrono commune** au PC, à l'iPhone et à l'iPad, de **nouveaux accueils**, la **météo**, les données de l'**app Santé** et un Jarvis en **blanc et bleu lavande**.

### Changé (révisions)
- **Le plan de révisions suit ce que tu fais vraiment** : une séance ratée ne s'empile plus. Chaque matin, les créneaux restants vont d'abord aux UV en danger (peu avancées, beaucoup d'heures prévues), sans ajouter d'heures ni toucher aux jours de repos. La page École montre la suite et ce qui ne rentre plus.
- **Dis ce que tu as révisé** : « j'ai fait 1 h de MA10 hier » dans la discussion, ou dans la page École. Le chrono École et le journal comptent aussi. Migration 050.
- **Heures du plan au choix** : aucune révision après 20 h 30, aucune session avant 8 h. « Rien avant midi » dans la discussion change la règle.
- Une tâche trop longue pour un trou du plan est coupée au lieu d'être oubliée.

### Ajouté (tendances et habitudes)
- **Tes cibles et tes tendances** dans le Bilan : la semaine face à ton mode P.A.C.E., ce qui baisse ou monte sur les 4 dernières semaines, et une seule chose à corriger d'abord. La même analyse arrive en notification le dimanche à 17 h. Tout est compté, sans IA.
- **Le plan apprend de tes habitudes** : il remplit d'abord les moments de la journée où tu tiens le plus tes sessions.
- **Règles proposées** : quand une habitude est nette (« Le matin, tu tiens 2 sessions sur 10 »), Jarvis propose une règle. Elle ne s'applique que si tu l'acceptes, dans le Bilan ou la discussion ; refusée, elle ne revient pas. Migration 051.
- **Alertes de retard seulement pour ce qui compte** : devoir, examen ou priorité 1. Les séances de révision ratées ne gonflent plus « à rendre » ni « En retard » : elles ressortent dans les tendances du Bilan et l'analyse du dimanche. Les petites tâches passées attendent, repliées, dans « Pas faites ».
- Autres règles au choix dans la discussion : fin du plan, durée des sessions, délais des relances.

### Ajouté (ce que Jarvis sait)
- **Page « Ce que Jarvis sait »** : ce qu'il a retenu sur toi, tes règles (heures, durées, délais) à changer d'un geste, ses méthodes et tes documents. Tout se corrige et s'efface.
- **« Retiens que… »** dans la discussion ajoute un fait. Le soir, Jarvis peut en proposer d'après tes discussions ; rien n'est utilisé sans ton accord. Migration 052.
- **Logs dans Système**, en onglet. Les méthodes apprises quittent Automatisations.

### Ajouté (notifications)
- **Jarvis te relance** dans les notifications de l'iPhone (Scriptable) : rien noté depuis 3 jours, sommeil pas saisi, heures de concentration, séances de sport ou sessions Pilotest qui manquent pour tenir ta semaine. Peu de messages : un genre revient au plus tous les 2 ou 3 jours. Ce qui est importé tout seul ne compte pas comme une saisie.
- Le rappel de 21 h 45 devient « Rien noté depuis 2 jours : raconte-moi en une phrase » quand Jarvis reste vide.

### Changé (notifications iPhone)
- **Liste Scriptable refaite** aux couleurs de Jarvis, en clair et en sombre : le titre dit la chose à faire, plus rien ne se chevauche, un rond marque comme lu et « Tout marquer lu » vide la liste.
- **GitHub ne noie plus le reste** : un groupe par dépôt dans la liste, un compteur dans le widget, une seule notification iOS par passage. Les messages de Jarvis passent en premier.
- Jarvis injoignable : un message clair et « Réessayer », au lieu d'une erreur Scriptable. À recoller dans Scriptable (`docs/mails.md`).

### Ajouté (accueil)
- **iPhone : la nébuleuse d'abord, tes onglets ensuite**. L'accueil s'ouvre sur Jarvis seul ; un glissé vers le bas fait monter 6 cartes (École, Santé, Concentration, Objectifs, Projet perso, Journal), avec leurs chiffres du jour.
- **iPhone : trois onglets en bas** (Jarvis, Concentration, Menu). Le menu montre toutes les pages en cartes, les plus utiles en grand, la note et le journal en premier.
- **Trois accueils au choix sur PC et iPad**, dans Personnalisation : la nébuleuse d'origine (toujours par défaut), la **nébuleuse entourée des 6 mêmes domaines**, en cartes de tailles différentes, et un nouveau **tableau de bord** avec les 7 onglets, les tâches à cocher et le minuteur. La taille de chaque carte suit son importance, au nombre d'or.
- « Ajouter du temps » est aussi dans la page Concentration.
- **Dans « Tableau de bord » et « Nébuleuse et cartes »** : les courbes (concentration, poids, sommeil, objectifs) défilent comme sur la nébuleuse d'origine, avec des listes d'échéances, des barres par jour et l'avancement de chaque objectif et projet.

### Changé (accueil)
- **Agenda et Objectifs ne font plus qu'une page**, Objectifs : ta semaine ou ton mois au choix en haut, le plan du jour, puis tes tâches et tes objectifs. Les anciens liens vers Agenda y mènent, et « ouvre agenda » marche toujours. Sur iPhone, la semaine s'ouvre sur aujourd'hui.
- **Le bouton « Menu » ramène là où tu as ouvert la page** : la nébuleuse si tu en viens, les grandes cartes sinon.
- **Le bouton « Menu » prend toute la largeur du contenu**, à la même place sur toutes les pages, sur PC comme sur iPhone et iPad.
- **Tes dernières notifications défilent dans cette bande** : les 3 dernières non lues des deux derniers jours, sans les alertes techniques. Un bouton arrête le défilement.
- **Les pages s'ouvrent et se ferment sans animation.**
- L'ancien tableau de bord est remplacé. Un accueil non choisi n'est plus téléchargé : la page d'accueil est plus légère.

### Changé et corrigé (révisions)
- **Plus de révision après l'examen** : le plan redistribué arrête chaque UV à son examen, ou à sa dernière date dans le plan d'origine. Les créneaux d'avant vont d'abord aux UV qui n'en auront plus ensuite.
- **Le plan du jour connaît l'heure des examens**, même écrite seulement dans le titre (« Final MA10 14h ») : rien n'est placé pendant, et les révisions de l'UV passent avant.
- **Les matins d'examen, le plan peut commencer à 8 h**, même avec « rien avant midi » : seulement pour une révision de cette UV qui n'a pas trouvé de place ensuite.
- **Une UV sous deux noms** : le plan de révisions accepte `"alias": {"RE10": "MA10"}`, et le temps des deux codes compte pour la même UV.
- **Relecture oubliée avant un examen** : elle quitte les tâches le lendemain au lieu de revenir chaque jour.
- **La relecture du jour de l'examen reste celle de cette UV** : elle n'est plus redistribuée à une autre, et passe en premier dans le plan du jour.

### Corrigé (mise à jour)
- **Mise à jour après la suppression d'une page** : la construction efface d'abord les types générés de l'ancienne version, qui la faisaient échouer.

### Corrigé (accueil)
- **Fenêtre de PC basse et accueil bien rempli** : la barre de discussion reste dans l'écran, le bouton « Envoyer » ne sort plus par le bas.

### Tests
- **Tests e2e deux fois plus rapides** : quatre couloirs en parallèle, chacun avec son API, son interface et sa base (`web/e2e/couloirs.ts`). `parcours.spec.ts` est découpé par domaine, et une PR de doc seule ne les lance plus.

### Ajouté (météo)
- **Météo du jour sur l'accueil**, une ligne par ville : températures, ciel et risque de pluie à partir de 30 %. « Il pleut samedi ? » marche aussi dans la discussion (7 jours). Villes à mettre dans `METEO_VILLES` (`secrets.env`), par Open-Meteo, sans compte ; sans ce réglage, rien ne s'affiche.

### Ajouté (app Santé)
- **Import de l'export de l'app Santé de l'iPhone** (`scripts/import_sante.py`, `docs/sante.md`) : pas, distance, calories actives, exercice, cœur au repos, variabilité cardiaque et VO2 max, une valeur par jour, sans compter deux fois l'iPhone et la montre. Les séances et les pesées vont dans le journal, seulement les jours où rien n'est noté. Un nouvel export complète le précédent ; une commande annule tout. Migration 049.
- **Page Santé** : dernières valeurs, évolution par mois et moyennes par an de ces mesures.

### Ajouté (suivis libres)
- **Tes propres champs, sans code** : « suis mon nombre de cafés par jour » dans la discussion, ou *Nouveau suivi* dans la page Journal, crée un champ (nombre avec unité, durée, oui/non ou texte). « 3 cafés aujourd'hui » le remplit.
- Courbes et comptes dans le Bilan ; Claude s'en sert pour répondre et pour le résumé de la semaine. Un suivi arrêté garde son historique. Migration 047.

### Ajouté (automatisations)
- **Routines** : « chaque dimanche à 18 h, crée la tâche revue » se lance toute seule. Une routine ajoute une tâche, pose un rappel dans l'app Rappels, refait le plan ou interroge Claude, avec une condition au besoin (« si je n'ai pas fait de sport »).
- **Méthodes apprises** : quand tu corriges Jarvis ou répètes une demande, il propose de retenir la façon de faire. Rien n'est suivi sans ton accord.
- **Demandes d'évolution** : ce que Jarvis ne sait pas faire, ou un bug que tu lui signales, devient un texte prêt à coller dans Claude Code.
- Tout se gère dans la discussion ou dans la nouvelle page Automatisations. Migration 048.

### Ajouté (discussion, finances)
- **Virements vers un livret, dits à Jarvis** : « j'ai viré 150 € vers mon Livret A » met à jour son solde et le plan d'épargne, « j'ai 2 500 € sur mon LDDS » le fixe. Jarvis relit ensuite tes comptes à la banque ; « actualise mes comptes » le fait aussi.
- **Projets financiers depuis la discussion** : « ajoute un projet voyage, train et hôtel, 200 euros pour le 15 juin » crée le projet dans Finances, avec son montant, sa date et son descriptif. Redemandé avec un autre montant ou une autre date, il est modifié, pas doublé. Sans montant, Jarvis le demande.
- **Descriptif d'un projet** : ce qu'il faut acheter ou prévoir, sur la carte du projet et dans ses formulaires. Migration 046.

### Corrigé (note du jour)
- Plus de lignes vides « Dit à Jarvis : "" » (ni « () » ou autres signes seuls) dans la note du jour quand tu ne racontes rien à Jarvis.

### Corrigé (cas limites, `docs/cas-limites.md`)
- **Dates** : « 29 février » compris (prochaine année bissextile), revue longue un dimanche sur deux même après une semaine 53, durées justes la nuit du changement d'heure.
- **Agenda** : cours une semaine sur deux ou répétés N fois, séances déplacées ou annulées, placés aux bonnes dates.
- **Deux appareils** : un journal resté ouvert n'efface plus ce que l'autre a écrit ; doubles appuis et ajouts simultanés comptés une seule fois et en entier.
- **Écrans** : mots très longs, téléphone de 320 px et iPhone couché ne coupent plus rien, les boutons de menu ne se chevauchent plus.
- **Saisies impossibles** (date hors calendrier, objectif supprimé) : un message au lieu d'une panne.

### Corrigé (concentration)
- **Pause du chrono commune à tous les appareils** : elle garde le temps affiché (au lieu de revenir à 00:00) et se voit en quelques secondes sur le PC, l'iPhone et l'iPad, qui peuvent la reprendre. Avant, le PC continuait de compter, puis refusait sa propre pause. Une pause laissée jusqu'au lendemain est oubliée (son temps est déjà enregistré). Migration 045.
- **Plein écran au-delà d'une heure** : les chiffres se réduisent pour tenir en largeur, téléphone debout ou couché.
- Fin de séance annoncée (son, notification) sur chaque appareil ouvert, plus seulement sur le premier qui la voit.

### Corrigé (tendances)
- **Bilan** : les valeurs à gauche des histogrammes (« 2 h 17 ») ne sont plus coupées.
- **Accueil** : les tendances de la carte Santé s'affichent en entier, et le dernier point des petites courbes est rond.

### Changé (mise en page)
- **Bilan, Santé, Système, Finances et projets** sur grand écran : l'essentiel dans une grande colonne, le reste à côté, au nombre d'or comme l'accueil. Moins de vide et moins de défilement (Finances : 2 466 → 1 796 px de haut). Rien ne change sur téléphone, sauf l'ordre : dans le Bilan, les objectifs passent avant le sommeil ; dans Finances, les livrets suivent les projets.

### Changé (thème)
- **Blanc et bleu lavande par défaut** : sans choix gardé, Jarvis s'ouvre en mode clair avec les couleurs « Graphite et lavande », même sur un appareil en sombre. Un choix déjà fait dans Personnalisation est gardé ; ambre, sauge, sombre et automatique restent disponibles. L'app installée et la page « Jarvis est éteint » suivent.

### Changé (logo)
- **Coins arrondis** : l'orbe violette est maintenant dans un carré aux coins arrondis et transparents (onglet, menu, app installée, lanceur PC, ScreenPad, README). L'icône iPhone et iPad reste un carré plein : iOS l'arrondit lui-même.

### Corrigé (finances)
- Boutons des cartes projet (modifier, archiver, supprimer) à 44 px au doigt sur iPhone et iPad.

## 1.0.0 — 22 décembre 2026

Première version publiée. Points forts : la **nouvelle page Finances** (plan d'épargne par règles, sans IA), la **galaxie des cours** avec les **pochettes de révision**, et une **navigation plus fluide**. Captures : `docs/images/release/` (données factices, `npx playwright test -c playwright.captures.config.ts`).

### Changé (domaines)
- **Les domaines des pages cachées ne sont plus proposés** (chrono, nouvel objectif) : avec `JARVIS_PAGES_MASQUEES=pilote`, la pastille « Pilote » disparaît. Un domaine déjà utilisé par un objectif reste.

### Ajouté (captures)
- **Captures de la release** sur ordinateur et iPhone, avec des données factices : accueil Jarvis et ses pages, vue des cartes, Finances, Galaxie, Pochettes, Bilan, Agenda, Concentration. Les cours de démonstration sont dans `web/captures/savoirs/`.

### Changé (finances)
- **Supprimer un frais fixe** (la catégorie entière, après confirmation ; la recréer avec le même nom la fait revenir avec son détail).
- **Grosses opérations filtrées** : toutes les opérations du mois, les plus grosses d'abord, avec les filtres *Dépenses seulement* et *Virements entre mes comptes* (affichés ou masqués), et *Voir les N opérations* au-delà des 8 premières.
- **Plan d'épargne**, calculé par règles écrites en dur, sans IA : un **seuil** sous lequel on ne touche plus aux livrets (1 000 € par défaut) ; ce qui le dépasse finance tout de suite les projets, puis ce qui reste chaque mois, projet après projet. Sous le seuil, les livrets sont remis à niveau d'abord. Le plan dit quoi mettre de côté ce mois-ci et où, estime une date pour les projets **sans date**, dit combien il manque par mois quand une date ne tient pas (et si relever l'épargne possible suffit), conseille où placer chaque projet selon son horizon (livret, fonds en euros, actions) et prévient des plafonds du Livret A, du LDDS et du LEP.
- **Virements entre ses comptes repérés seuls** : un même montant qui sort d'un compte relié et arrive sur un autre en quelques jours, ou un virement vers soi (vers un livret), n'est plus compté à la fois en revenu et en dépense. Les tuiles du mois disent *Entré*, *Sorti*, *Reste* et *Sur tes comptes*, et le total des virements internes laissés de côté est indiqué. La moyenne des revenus lus à la banque en tient compte aussi.
- **Modifier un projet** (nom, montant visé, date) depuis sa carte.
- **Épargne possible** : un maximum mis de côté chaque mois pour les projets ; vide, tout ce qui reste après les frais fixes.
- **Revenus et frais fixes détaillés** : les revenus mensuels se détaillent par source (salaire, autres activités, aides, et toute ligne ajoutée) ; chaque frais fixe peut se déplier en lignes (Logement → loyer, électricité ; Abonnements → Canal+, banque…), dont la somme remplace son montant unique. Le salaire du mois saisi à la main disparaît : revenus et dépenses du mois sont ceux lus à la banque.
- **Page Finances et projets**, tournée vers les objectifs : des **projets** (permis moto, voyage…) avec montant visé et date facultative, ce qui y est mis de côté (ou repris), et surtout **quand chacun sera atteint** avec ce qui reste chaque mois (salaire − frais fixes), les projets étant financés l'un après l'autre. Le calcul indique aussi combien mettre de côté par mois pour tenir une date, et prévient quand elle ne sera pas tenue.
- **Salaire et frais fixes** : le salaire du mois se saisit (sinon les crédits lus à la banque ; pour les projets, la moyenne des 3 derniers mois) ; les catégories deviennent les frais fixes mensuels (loyer, abonnements, courses prévues…).
- **Livrets** : formulaire « Nouveau livret » (nom, solde), solde modifiable dans la liste ; saisi à la main (la banque ne les partage pas). **Grosses opérations du mois** : *Écarter* un virement vers un livret ou entre ses comptes.
- Retirés : la saisie de dépenses et la liste « À classer » (le tri des achats reste dans l'appli Bankin'). Le Bilan montre les projets au lieu des dépenses par catégorie.

### Ajouté (banque)
- **Comptes bancaires en lecture seule** (page Finances, section Banque) par Enable Banking, agrégateur agréé gratuit pour un usage personnel : soldes et opérations lus deux fois par jour (ou *Relever*), jamais de virement. Les débits du mois font les dépenses, les crédits les revenus. Mise en place : `docs/banque.md`.

### Corrigé (banque)
- Relier une banque n'échoue plus (erreur 500) quand elle renvoie un compte sans identifiant (`uid`), par exemple un compte bloqué ou fermé : Jarvis le cherche dans la session, sinon l'ignore et garde les autres.
- Journal (`jarvis.log`) : chaque étape (connexion, comptes lisibles ou ignorés, relève) et chaque refus d'Enable Banking (code et message) y sont notés, sans IBAN ni montant.

### Corrigé (audit)
- **Rappels de l'iPhone** : si une liste revient vide du serveur d'agenda alors que Jarvis y connaît au moins 3 rappels (Radicale réinstallé ou restauré), l'échange de cette liste est suspendu et noté dans les logs, au lieu d'annuler toutes les tâches d'un coup.
- **Mails** : une seule relève à la fois. Le bouton « Relever » pendant la relève automatique répond « déjà en cours » au lieu de traiter les mêmes mails deux fois (tâches et notifications en double).
- **Alertes de panne** : seuls les mails de `@healthchecks.io` (ou d'un de ses sous-domaines) deviennent des alertes ; une adresse qui finit seulement par « healthchecks.io » n'en est plus une.

### Ajouté (qualité)
- **Accessibilité vérifiée à chaque PR** : axe-core (Deque) passe sur toutes les pages, en mode clair et sombre, sur ordinateur et iPhone, avec les règles automatiques des WCAG 2.2 niveau AA (`web/e2e/accessibilite.spec.ts`).
- **Lighthouse (Google) à chaque PR** : performance, accessibilité et bonnes pratiques de l'accueil, du journal, des finances et de l'agenda, sur ordinateur ; 100 partout aujourd'hui, seuils à 90 pour la performance et 100 pour le reste (`web/e2e/lighthouse.spec.ts`).

### Corrigé (accessibilité)
- Badge « Examen » des tâches : texte foncé sur le rouge en mode sombre (contraste AA ; il était blanc, illisible).
- Calendrier des tâches : jours hors du mois lisibles (contraste suffisant), structure annoncée correctement aux lecteurs d'écran (groupe de boutons au lieu d'une grille incomplète).
- Points des carrousels : zones de clic de 24 px (44 px au doigt) sans chevauchement.
- Liens des domaines de l'accueil : leur nom pour les lecteurs d'écran reprend tout le texte affiché.
- Semaine heure par heure et commandes de la page Système : les zones qui défilent s'atteignent au clavier.

### Corrigé (navigation)
- **Menu ouvert** : faire défiler ne fait plus bouger la page derrière (ni basculer l'accueil vers les grandes cartes) ; seule la liste du menu défile.
- **Clics plus réactifs** : l'animation de changement de page dure 0,4 s au lieu de 0,55 s. L'accueil, et donc le bouton « Menu », n'attend plus les aperçus des grandes cartes ni l'agenda : ils arrivent juste après.
- **Bouton « Menu »** : le bouton de retour des pages s'appelle « Menu » (« ← Menu », « Menu → », « ↑ Menu ») au lieu de « Aujourd'hui », Depuis une des 8 grandes cartes du bas (Finances…), il ramène sur la vue des 8 cartes ; depuis les autres pages, il remonte toujours sur Jarvis (avant, il ramenait à la dernière vue affichée, donc parfois aux cartes).

### Changé (accueil « Tableau de bord »)
- **Le tableau de bord de l'accueil est refait dans l'esprit de la bande du ScreenPad** (Personnalisation → Accueil → Tableau de bord) : ce qui est prévu maintenant et la suite, l'outil de concentration avec l'orbe, toute la journée en ruban, les tâches du jour ou en retard à cocher ou reporter (avec « Annuler »), les échéances ou la semaine, et les six domaines en chiffres clés. Il se met à jour tout seul chaque minute. Le calendrier du mois et la liste des tâches sans date n'y sont plus : ils restent dans l'Agenda.

### Changé (ScreenPad)
- **La bande du ScreenPad est refaite** aux couleurs de Jarvis (lavande, en clair) : ce qui est prévu maintenant, l'outil de concentration complet (chrono et Pomodoro, domaines, durées, plein écran) avec l'orbe au creux du cadran, les tâches du jour ou en retard, les échéances ou la semaine, et toute la journée en ruban avec un repère sur l'instant. Une touche lune passe la bande en sombre. Une tâche cochée ou reportée par erreur s'annule.
- **Une vraie appli** (`scripts/screenpad.py`) remplace Brave en mode kiosque : elle trouve le ScreenPad quel que soit le zoom de GNOME, se cache quand il est éteint, attend le serveur et revient toute seule. Elle s'installe sur le PC qui a le ScreenPad, avec l'adresse de Jarvis (`docs/installation.md`) ; `scripts/mettre-a-jour.sh` ne l'installe plus.

### Corrigé (ScreenPad)
- **Jarvis sur un serveur** : les raccourcis de la bande s'ouvraient sur le serveur ; ils s'ouvrent sur le PC, sur l'écran principal. La route `POST /ecran/ouvrir` disparaît.
- **Compte à rebours** : pendant un Pomodoro, la bande affichait le temps écoulé au lieu du temps restant.
- **Icône « plein écran »** de la page Concentration, écrasée, redevenue lisible.

### Changé (logo)
- **Nouveau logo : l'orbe violette sur fond violet sombre**, pour l'icône de l'écran d'accueil (iPhone, iPad, PC), l'onglet du navigateur et le menu. Sur iPhone, la nouvelle icône s'affiche après avoir supprimé puis rajouté Jarvis à l'écran d'accueil. L'icône du lanceur PC (`scripts/jarvis.png`) et celle de l'appli ScreenPad (`scripts/screenpad.png`) suivent aussi.

### Corrigé (Revue)
- **Priorité effacée pendant la saisie** : changer le mode de la semaine juste avant d'écrire une priorité pouvait effacer le texte tapé sans l'enregistrer. Les champs ne reprennent plus la valeur du serveur que si elle a changé.

### Changé (Santé)
- **L'onglet Sport s'appelle Santé** (barre du bas, menu, carte de l'accueil, titre de la page). Il garde sport, kiné, poids et sommeil. L'adresse reste `/sport`, et « ouvre sport » marche toujours.

### Corrigé (Minuteur)
- **Séance comptée deux fois** : quand le PC, l'iPhone et l'iPad voyaient la fin d'une séance au même instant, ses minutes pouvaient s'ajouter deux fois au journal. Seul le premier écran l'arrête maintenant.

### Retiré (données de départ)
- **Plus de programmes, d'étapes ni de liens Pilote dans les données d'une base neuve**. La page Pilote démarre vide, et chacun ajoute les siens. Une base existante ne change pas.

### Ajouté (Échanges : pochettes de révision)
- **« Regroupe-moi tout sur AI05, je veux réviser »** : Jarvis crée une pochette avec les fichiers de cours de la matière (toutes années confondues, et ceux qui parlent du sujet), les notes Obsidian de la matière et ses échéances ouvertes (action de discussion `regrouper`). Claude connaît la liste des matières de tes fichiers de cours. Une pochette du même titre refaite le même jour remplace l'ancienne, et rien n'est créé si rien n'est trouvé.
- **Vue Pochettes de la Base de connaissance** (la page Cours s'appelle maintenant Base de connaissance) : les pochettes, de la plus récente à la plus ancienne. Chaque fichier ouvre sa fiche ou se télécharge (PC, iPhone, iPad), chaque note s'ouvre dans Obsidian. Supprimer une pochette ne touche jamais aux fichiers.

### Ajouté (Mails → agenda, emploi du temps et tâches)
- **Les mails mettent à jour l'agenda et l'emploi du temps** : un rendez-vous déplacé ou annulé, un cours déplacé, annulé, changé de salle ou finalement maintenu sont appliqués dans Jarvis, avec une notification. Le plan des jours touchés est refait tout seul, y compris quand un mail ajoute un rendez-vous.
- **Les mails créent des tâches** : paiement refusé ou impayé (« Régulariser le paiement Free Mobile »), document demandé par la CAF ou la CPAM (« Fournir l'attestation de loyer à la CAF »), avec l'échéance du mail ; une relance ne fait pas de doublon. Ces relances sont lues même quand elles arrivent comme un envoi en nombre.
- **Cours modifiables depuis la discussion** (« le TD d'AI05 passe en FB110 », « le cours de lundi est annulé », « remets-le ») : nouvelle action `modifier_cours`. Claude voit les rendez-vous et les cours des 14 prochains jours.

### Corrigé (Discussion)
- **Jarvis modifie les tâches qu'il vient de créer** : « fais-le pour demain », « reporte ça à lundi », « c'est fait », « supprime-la » changent l'échéance, cochent ou suppriment la tâche (nouvelle action `modifier_tache`, Claude voit le numéro de chaque tâche). Une suite courte compte comme la demande en cours, au lieu d'être ignorée. Ce qui n'a pas pu être fait s'affiche avec ✗ au lieu de rester silencieux.
- **Déplacer ou annuler un rendez-vous depuis la discussion** (« décale mon rdv à 17 h ») : même durée qu'avant, plan des jours concernés refait, agenda de l'iPhone mis à jour à la synchronisation suivante.
- **Jarvis se connaît** : il sait quelle version tourne, ses derniers changements, la version de sa base et le plan de son dernier audit (« quelle est ta version ? », « quel lot reste-t-il ? »).
- **Demande perdue en route** : le chat dit qu'elle n'est pas arrivée et la remet dans la saisie, au lieu de « Je n'arrive pas à joindre l'API ».
- **Réponse quand Claude ne répond pas** : Jarvis dit que la demande n'a pas été faite, au lieu d'ajouter la liste des relances, qui n'avait rien à voir. Demander « un résumé pour Claude Code » donne ce qui a été demandé, fait et raté, sans parler d'API ni de droits.

### Ajouté (Mails)
- **Gmail alimente Jarvis** (`docs/mails.md`) : les invitations et les mails qui fixent un rendez-vous l'ajoutent dans l'agenda (Claude lit les mails qui en parlent), avec une notification qui permet de l'annuler. Les convocations aux examens et les annonces d'examen des enseignants ajoutent les examens sur la page École (UV, heure, salle). Les mails de GitHub et de healthchecks.io deviennent aussi des notifications. Plusieurs boîtes Gmail possibles. Lecture seule : rien ne change dans Gmail.
- **Notifications sur l'iPhone** : widget et script Scriptable (`scripts/scriptable/jarvis-notifications.js`).

### Ajouté (Fiabilité, lot 2 de l'audit)
- **Sonde toutes les 5 minutes** (`scripts/sonde.sh`, timer `jarvis-sonde`) : si Jarvis ne répond plus, elle le relance toute seule ; elle vérifie aussi que les disques sont montés et pas pleins, et prévient healthchecks.io (`JARVIS_HEALTHCHECKS_URL`), qui envoie le mail.
- **Textes limités** : chaque texte envoyé à l'API a une longueur maximale (20 000 caractères pour les notes, 500 pour le reste), et l'audio de la dictée est lu par morceaux, coupé au-delà de 20 Mo même sans `Content-Length`.
- **Python 3.14 partout** (`.python-version`, comme le serveur et le Zenbook) ; dépendances figées régénérées.

### Ajouté (README)
- **Captures d'écran** de l'accueil (ordinateur et iPhone, thèmes sombre ambre et clair lavande), refaites avec des données factices par `npx playwright test -c playwright.captures.config.ts`.

### Retiré (ménage)
- **Scripts Scriptable iOS** (widget des tâches du jour et minuteur Pomodoro) et leur doc : plus utilisés, la PWA fait les deux.
- **Reprise des anciens noms DynaStasis** dans `mettre-a-jour.sh` : la migration est faite partout.
- **Restes de Syncthing** (`db/.stignore`, ligne du `.gitignore`) : la base n'est plus synchronisée entre machines.

### Ajouté (Fiabilité, audit du 14 décembre)
- **Sauvegarde du soir plus complète** : en plus de la base, une archive des fichiers que la base ne contient pas (méthode, plans de révision, réglages et secrets, agendas Radicale), et une copie des deux sur un 2e disque (`JARVIS_SAUVEGARDES_COPIE`, par exemple le SSD).
- **Mise à jour sans longue coupure et avec retour arrière** : l'interface se construit pendant que Jarvis tourne encore ; si quelque chose échoue après l'arrêt, ou si Jarvis ne répond pas à la relance, `mettre-a-jour.sh` revient tout seul à la version et à la base d'avant.
- **`scripts/verifier.sh`** : les contrôles de la CI en local, lancés avant chaque push par `.githooks/pre-push`.
- `.gitignore` : `secrets.env` et les fichiers de base, où qu'ils soient.
- Audit cyber, dev et fiabilité : `docs/AUDIT-2026-12-14.md`.

### Changé (CI)
- **Les tests GitHub tournent sur le Zenbook** (runner auto-hébergé, label `jarvis-zenbook`) au lieu des serveurs de GitHub : gratuits et illimités, mais seulement quand le Zenbook est allumé. Voir « CI sur le Zenbook » dans `docs/installation.md`.

### Ajouté (Dictée)
- **Un PC plus puissant peut transcrire à la place du petit serveur** : avec `DICTEE_DISTANT` (adresse du service `src/api/dictee_distante.py`, lancé par exemple sur le Zenbook avec `large-v3-turbo`) et le même `DICTEE_JETON` des deux côtés, Jarvis lui envoie l'audio. S'il est éteint ou ne répond pas en 3 s, la dictée se fait sur place avec le modèle local, comme avant.
- **Whisper quitte la mémoire après 5 minutes sans dictée** (réglage `DICTEE_LIBERER_APRES`, `0` pour le garder) : environ 300 Mo rendus au petit PC entre deux dictées ; la suivante recharge le modèle en quelques secondes. `DICTEE_COEURS` règle le nombre de cœurs de calcul (1 par défaut).

### Corrigé (Dictée)
- **Une dictée dans la note du jour est enregistrée par le PC lui-même** (`POST /api/v1/dictee?note=…`) : elle arrive dans la note même si l'app est fermée ou le téléphone en veille pendant la transcription. Avant, le texte revenait dans le champ et se perdait s'il n'était pas ajouté à la main.
- **Rien ne se perd** : chaque enregistrement est gardé sur le PC avant d'être transcrit, avec son texte, pendant 30 jours (`dictees/` à côté de la base, réglage `JARVIS_DICTEES`).
- **L'API reste disponible pendant une dictée** : ouvrir l'app ne charge plus Whisper (500 Mo, qui bloquaient l'API du petit PC au lancement, d'où « Jarvis démarre… ») ; il se charge à la première dictée, calcule sur un seul cœur, et le modèle par défaut devient `base` (plus léger ; `DICTEE_MODELE=small` pour revenir au précédent).

### Ajouté (Galaxie des cours)
- **Cours : vue Galaxie** (`/cours?vue=galaxie`, bascule « Dossiers | Galaxie ») : tes périodes, matières et notions en graphe. Une notion commune relie les matières qui en parlent, et la même matière est reliée d'une année à l'autre (Maths en PT ↔ Mathématiques en PCSI). Zoom à la molette ou en pinçant, recherche, panneau de détail qui mène à la liste ou à la fiche du fichier ; les fichiers récents de chaque matière s'affichent d'une touche. Moteur repris du web-graph de second-brain (MIT, voir `NOTICE`).

### Ajouté (Cours, Système, Logs)
- **Cours** devient une grande carte de la vue du bas de l'accueil (avec le nombre de fichiers et la date de mise à jour), à l'adresse `/cours`, et n'est plus un lien de la page École. La vue du bas a maintenant 8 cartes, en deux rangées de 4.
- **Système : « Ce qui tourne sur le PC »** : services Jarvis et pilotage à distance (`systemctl --user status jarvis claude-remote`), ports ouverts (`ss -ltnp`), programmes les plus gourmands (comme `htop`, en photo), charge, mémoire et disque. Chaque sortie se copie pour la coller à Claude.
- **Logs : commandes à copier** depuis l'ordinateur de dev : lancer le Jarvis de dev, rafraîchir sa base avec la vraie, mettre le vrai Jarvis à jour, suivre son journal, voir ses programmes. Réglages `JARVIS_SSH` (PC de Jarvis, ex. `moi@mon-serveur`) et `JARVIS_DEV_DOSSIER` (défaut `~/Projets/jarvis`).

### Ajouté (Savoirs)
- **Onglet Savoirs** (devenu **Cours**) : tes fichiers de cours, en lecture seule (Jarvis n'y écrit ni ne déplace jamais rien). Dossiers à régler dans `JARVIS_SAVOIRS_DOSSIERS` (secrets.env, séparés par « : »). Arbre des dossiers avec fil d'Ariane, fiche d'un fichier (ouvrir, télécharger, aperçu PDF, image ou texte), et **Reliés** : même matière dans un autre semestre ou une autre année (« Maths » en PT et « Mathématiques » en PCSI), même sujet (mots-clés communs), même dossier. **Recherche dans le contenu** des PDF, documents, textes et code. L'index se met à jour chaque nuit et par le bouton « Actualiser ». Lire le texte des PDF demande `pdftotext` (`sudo apt install poppler-utils`).
- « Demande à Jarvis » cherche aussi dans tes fichiers de cours et cite le fichier.

### Modifié

- **Plus de nom « DynaStasis » dans le code** : variables `JARVIS_*` (`JARVIS_API_TOKEN`, `JARVIS_DB`, `JARVIS_ENV_FILE`, `JARVIS_SAUVEGARDES`…), base `~/.local/share/jarvis/jarvis.db`, réglages `~/.config/jarvis/`, sauvegardes `~/.local/share/jarvis/sauvegardes/jarvis-*.db`. `scripts/mettre-a-jour.sh` déplace l'ancienne installation une seule fois, Jarvis arrêté. Le crédit à DynaStasis reste dans `README.md`, `LICENSE` et `NOTICE`.

### Corrigé (minuteur iPhone)
- On ne pouvait ni mettre en pause ni arrêter facilement une séance : il n'y avait pas de pause, et le menu n'apparaissait qu'après 8 à 16 s d'attente du réseau quand le PC était éteint.

### Corrigé (accueil)
- L'accueil sur grand écran n'a plus de barre de défilement : la brume de la nébuleuse dépassait en bas de l'écran (22 px en 1920×1080).

### Corrigé
- Note du jour : une heure écrite en toutes lettres n'est plus perdue. « réveillé vers midi, midi et demi » donne bien « Lever : 12:00 » ; « 2h du matin », « minuit et quart », « 8h du soir » et les fourchettes (première heure gardée) sont compris. Une mesure que Jarvis ne sait pas lire reste proposée, « valeur à corriger », au lieu de disparaître, et ce que Jarvis écarte des réponses de Claude est noté dans Logs.

### Ajouté
- **Onglet Concentration refait**, sur le modèle de la page « Jarvis est éteint » : bascule Minuteur / Chrono, deux barres de pastilles (domaine, puis durée 25, 50, 90 min ou Perso), grand cadran à anneau et chiffres fins, **bruit blanc** (généré, sans fichier) et **plein écran** (fond noir, grands chiffres, bouton lecture/pause ; touche F, Échap pour sortir). L'horloge à plaquettes et le cadran à tirets sont retirés.
- **Minuteur iPhone : vraie interface** : page plein écran (pastilles de domaine, cadran, Pause / Reprendre / Terminer, annulation en deux touches, plein écran noir à grands chiffres, bruit blanc, thèmes clair et sombre) affichée tout de suite, le réseau passant après. Widget refait : heure de fin, barre de progression, état en pause.
- **Minuteur sur la page « Jarvis est éteint »** : l'écran se coupe en deux, minuteur de concentration et note du jour (côte à côte sur iPad et PC). Pomodoro 25/50/90 min ou chrono libre par domaine, pause, plein écran, bruit blanc, son de fin. Les séances attendent sur le téléphone puis partent vers Jarvis dès qu'il répond, à leur vraie heure, sans doublon ; la page ne quitte plus une séance en cours quand le PC revient.
- **Minuteur iPhone (Scriptable)** : Pomodoro ou chrono libre avec une vraie alerte de fin même téléphone verrouillé, pause de 5 min, widget au compte à rebours en direct (écran d'accueil et écran verrouillé), Siri. Marche sans réseau : les séances partent vers Jarvis dès qu'il répond, à leur vraie heure, sans doublon (`POST /concentration/ajouter` accepte `debut`). Installation : `docs/minuteur.md`.
- **La méthode des 3 documents** : la Boussole, l'Unfair Advantage et le PAO décrivent le projet perso et ses objectifs. Jarvis les lit (`~/.local/share/jarvis/methode/`, hors du dépôt) : la discussion aide à atteindre l'objectif et rappelle les limites rouges, le résumé de la semaine la juge face à la Boussole et au PAO. Modèles vierges dans `docs/methode/modeles/` ; l'onboarding écrit les 3 documents avec la personne avant de régler Jarvis.
- La discussion avec Jarvis remplit la note du jour : ce que tu lui racontes de ta journée y est ajouté (« Dit à Jarvis : … ») et trié comme le reste. Ce qu'il a déjà enregistré n'est pas reproposé, et plus largement une proposition déjà présente dans le journal, les tâches ouvertes ou l'agenda est retirée.
- Jarvis (la nébuleuse) écrit dans le journal quand on le lui demande (« note que je me suis levé à midi », « je pèse 72,4 ») et valide la note du jour (« valide ma note »). « Fais le boulot de ma note » : il en tire lui-même mesures, tâches et rendez-vous.
- PC éteint : au lieu d'un écran vide, l'iPhone affiche « Jarvis est éteint » avec une note à écrire. Elle reste sur le téléphone et part dans la note du jour (avec son jour et son heure d'écriture) dès que Jarvis répond. Il faut ouvrir Jarvis une fois, PC allumé, après la mise à jour.
- Onboarding pour installer Jarvis chez soi : `BIENVENUE.md` explique les 3 documents de base (README, installation, CLAUDE.md), et `/onboarding` dans Claude Code guide la personne : ses projets, les pages utiles pour elle, ses réglages, l'installation. Nouveaux réglages `JARVIS_PRENOM` et `JARVIS_PROFIL` (Claude parle de la bonne personne) et `JARVIS_PAGES_MASQUEES` (pages cachées du menu, des onglets et de l'accueil, ex. `pilote`).
- Apparence au choix : mode automatique, clair ou sombre, et une troisième couleur, « Graphite et lavande » (inspirée de Second Brain). Chaque couleur a sa version claire. Réglable dans Personnalisation ou par Ctrl+K (« Thème clair », « Thème sombre »…).
- Accueil au choix (page Personnalisation ou Ctrl+K) : « Jarvis » (la nébuleuse, par défaut) ou « Tableau de bord », inspiré de Second Brain, qui remplace la nébuleuse dans la vue du haut. À gauche, une barre latérale avec les six domaines (chiffre clé et petit graphe) et « Parler à Jarvis » (panneau en bas à droite) ; à droite, la date et un résumé en pastilles (tâches ouvertes, en retard, rendez-vous, sessions, journal), puis les échéances groupées (en retard, aujourd'hui, cette semaine, plus tard ; cochables), les tâches sans date, le mois (un point sous les jours chargés), les rendez-vous et le plan du jour. Les 7 grandes cartes restent dans la vue du bas.
- Accueil Jarvis en deux vues distinctes, sur grand écran en paysage : un geste vers le bas (molette, pavé tactile, glissé, Page suivante) bascule d'un coup vers la vue du bas, qui monte par-dessus Jarvis (Jarvis recule et s'assombrit) ; vers le haut, retour à Jarvis. Jamais d'entre-deux. La vue du bas occupe tout l'écran avec les 7 pages qui n'ont pas de carte sur l'accueil, en grandes cartes (Finances, Logs, Bilan, Revue, Pilote, Système, Personnalisation). Rien ne change sur téléphone et iPad en portrait.
- Nouvelle page **Personnalisation** : visuel de l'accueil, mode clair ou sombre et couleurs, sortis de Système (qui y renvoie).
- Les 7 grandes cartes montrent un aperçu : dépenses du mois et barre du budget (Finances), erreurs des dernières 24 h (Logs), concentration sur 7 jours avec sa courbe (Bilan), revue et priorités de la semaine (Revue), programmes actifs et parcours (Pilote), santé de la base et dernière sauvegarde (Système), couleurs disponibles (Personnalisation).
- Revenir à Aujourd'hui depuis une page ouverte dans la vue du bas ramène à la vue du bas, et non plus à la nébuleuse.
- Le bouton de retour à Aujourd'hui montre où est l'accueil : à droite (« Aujourd'hui → ») pour Concentration, Sport et École, ouvertes depuis la colonne de gauche ; vers le haut (« ↑ Aujourd'hui ») pour les pages des grandes cartes.
- Finances, Bilan, Pilote, Logs, Système, Personnalisation et Revue utilisent davantage la largeur de l'écran.

### Règles de Jarvis et plan du jour
- **Règles de Jarvis**, un petit système expert sans IA, listé dans Système. Elles corrigent les petits cas qui faussaient le plan du jour, comme « cours de AI05 de 8 à 11h puis kiné à 11h » écrit à minuit et oublié :
  - une ligne faite de créneaux à heure fixe (cours, TD, kiné, médecin, réunion…) devient un rendez-vous par créneau, sans attendre Claude ;
  - la nuit (avant 5 h), « demain » est le jour qui commence ;
  - Claude reçoit ces règles, et une séance à venir ou une tâche à heure fixe qu'il proposerait devient un rendez-vous.
- Le plan du jour se refait tout seul quand un rendez-vous ajouté après coup (note validée, Calendrier, iPhone) chevauche une session à venir. Les sessions commencées restent, et celles retirées ne reviennent pas.
- 20 min de trajet sont gardées libres avant et après un rendez-vous de santé (kiné, médecin…).
- Sur le Jarvis de dev, la page Note prévient que la note n'ira pas dans le vrai Jarvis.

### Changé
- Tableau de bord plus épuré : tâches et plan du jour en lignes fines, sans filet ni carte (32 px à la souris, 44 px au doigt).
- « Cette semaine » (mode, compteurs, 3 priorités) quitte Objectifs pour la page **Revue du dimanche**, au-dessus de la revue.

### Journal des logs
- Jarvis note ses erreurs dans `~/.local/state/jarvis/jarvis.log` : erreurs et lenteurs de l'API (avec la trace pour une erreur 500), messages des services (agenda, dictée…), API injoignable vue par l'interface, erreurs JavaScript du navigateur. Jamais de données saisies.
- Nouvelle page **Logs** (depuis Système ou le menu) : dernières entrées, filtre Erreurs / Avertissements / Infos, bouton Copier pour les coller à Claude.
- Quand l'API démarre encore, les pages affichent « Jarvis démarre… » et réessaient toutes les 2 s au lieu d'une erreur.

### iPad en portrait
- Tenu en portrait, l'iPad passe tout seul en **version téléphone** sur toutes les pages : une colonne et la barre d'onglets en bas. En paysage, rien ne change ; l'iPhone et l'ordinateur non plus.
- Corrige au passage les colonnes trop étroites de la page Objectifs en iPad portrait.

### Dictée vocale
- Bouton **micro** dans la discussion avec Jarvis et dans la Note du jour : un appui pour parler, un second pour arrêter ; le texte arrive dans le champ, à relire avant d'envoyer. Fonctionne sur iPhone et iPad (adresse HTTPS Tailscale).
- Transcription par **Whisper sur le PC** (`faster-whisper`, modèle `small`, en français) : gratuit, hors ligne, rien n'est envoyé à un service en ligne. Le modèle (~500 Mo) se télécharge une fois, au premier usage. Les phrases que Whisper invente sur du bruit (« Sous-titres réalisés par… ») sont écartées.

### Concentration
- Page Concentration refaite : à côté du chrono, le **jour choisi** (sessions et total) avec un formulaire pour noter du temps fait sans le chrono, **à n'importe quel jour passé** (champ date ou clic sur la courbe). En dessous, la **courbe des 30 derniers jours** avec la moyenne par jour, le total et le nombre de jours travaillés.
- Carte Concentration de l'accueil : aperçu de la courbe sur 14 jours ; « Ajouter du temps » permet aussi de choisir le jour.
- API : `POST /concentration/ajouter` accepte `date` (refus d'un jour futur) ; nouvelle route `GET /concentration/courbe?jours=30`.

### Accueil épuré
- Les six domaines de l'accueil ne sont plus des cartes : du texte (titre, chiffre clé, phrase) et de petits graphes posés sur le fond, sans cadre, sans icône ni flèche. Toute la zone d'un domaine est cliquable (les boutons qu'elle contient gardent leur action) ; un léger fond apparaît au survol.
- Plus de cercle (graduations et arc d'avancement) autour de la nébuleuse.
- Changer de jour : un clic sur le titre « Aujourd'hui » ouvre le calendrier ; les boutons « ← Veille » et « Lendemain → » disparaissent. « Revenir à aujourd'hui » reste quand un autre jour est affiché.
- Titres des pages et des blocs du journal sans icône à côté : le texte seul.
- Bande du ScreenPad dans le même esprit : colonnes sans cadres, raccourcis en texte, sans icônes.
- Développement : ports du Jarvis de dev réglables (`JARVIS_DEV_WEB_PORT`, `JARVIS_DEV_API_PORT`, `JARVIS_DEV_TS_PORT`) pour lancer plusieurs essais côte à côte.

### Corrigé
- Arrêt de Jarvis (et donc `mettre-a-jour.sh`) : un numéro de processus périmé faisait quitter le lanceur en silence, sans rien arrêter ; la mise à jour laissait alors tourner l'ancien code. L'arrêt continue désormais, et libère aussi les ports 8520, 8521 et 5232 si un processus orphelin y est resté.
- **La journée se planifie toute seule** chaque matin (à partir de 6 h, ou au démarrage de Jarvis s'il est allumé plus tard) : tâches placées entre les cours et les rendez-vous, et sessions envoyées dans le Calendrier. Avant, il fallait appuyer sur « Planifier ma journée », sinon la journée et le Calendrier restaient vides. Un plan fait ou retouché à la main n'est jamais écrasé.
- Le bouton « ← Aujourd'hui » des pages ramène toujours à l'accueil ; avant, il revenait à la page ouverte juste avant. Échap, Ctrl+Z et Alt+← gardent le retour à la page précédente.

### Méthode de la semaine
- **Mode de la semaine** (Nominal, Plan B, Dégradé, Survie) et ses cibles : sommeil 8 h, séances de sport, sessions Pilotest, révision (chrono domaine École), projets perso (chrono Projet perso). Compteurs du lundi à aujourd'hui, en haut de la page Objectifs ; le mode peut baisser en cours de semaine. Une semaine sans choix reprend le mode de la précédente.
- **3 priorités de la semaine**, modifiables et cochables (Objectifs et bande du ScreenPad).
- Page **Revue du dimanche** (`/revue`) : bilan de la semaine passée, échéances des 8 jours et choix du mode, 3 priorités, et un dimanche sur deux la revue longue (planning des 2 semaines, Boussole, livrables). Oubliée le dimanche, elle se rattrape le lundi. Bouton « Faire la revue » sur Objectifs et sur la bande quand elle est due.
- **Sessions Pilotest** (page Pilote) : date, durée, score sur 100, note ; courbe des scores ; comptées dans la semaine.
- API : `GET /semaine`, `PUT /semaine/{lundi}`, `POST /semaine/{lundi}/revue`, `GET|POST /pilotest`, `DELETE /pilotest/{id}`. Migration 035 (tables `semaines`, `pilotest_sessions`, ajouts seulement).

### Bande du ScreenPad
- Page **`/ecran`** pour l'écran tactile sous l'écran principal (1920 × 515) : session ou rendez-vous en cours et suivants, minuteur 25 min (démarrer, pause, arrêter), tâches du jour à cocher d'un toucher, jauges des objectifs (sommeil, concentration…), échéances à venir, raccourcis (note, Jarvis, planifier la journée, concentration, objectifs). Tout tient sans défiler, rafraîchi chaque minute. Les raccourcis ouvrent la page dans le navigateur habituel, sur l'écran principal (`POST /api/v1/ecran/ouvrir`, liste fermée de pages), au lieu de la poser par-dessus la bande. Appli **ScreenPad** avec son icône dans le centre d'applications (une seule bande à la fois, « Fermer la bande » au clic droit).
- `scripts/ecran.sh` l'ouvre en plein écran sur le ScreenPad (Brave en kiosque via XWayland, position lue avec xrandr) ; Alt+F4 la ferme.
- En dev, plus de pastille Next.js par-dessus la page.

### Environnement de développement
- Le Jarvis de dev s'ouvre aussi depuis l'iPhone et l'iPad : `https://<nom-du-pc>.ts.net:8444` (Tailscale), pendant que `scripts/dev.sh` tourne.
- **Le vrai Jarvis vit à part** : `~/Jarvis`, une copie de travail toujours sur `origin/main`, avec ses données dans `~/.local/share/jarvis/` (base et plans de révision). Changer de branche ou développer dans le dépôt ne le touche plus.
- `scripts/mettre-a-jour.sh` l'installe puis le met à jour après chaque fusion : dépendances, arrêt, sauvegarde, migrations, icône, sauvegarde du soir, relance. La première fois, il y déplace la base.
- `scripts/dev.sh` : Jarvis de dev sur http://localhost:8530 (API 8531), rechargé à chaque modification, sur une copie de la vraie base (`scripts/dev.sh copie` pour la rafraîchir), agenda coupé, Obsidian de test, badge « DEV ».
- Tests e2e sur leurs propres ports (8540/8541) et leur propre construction (`.next-e2e`) : plus besoin d'arrêter Jarvis.
- `scripts/jarvis-launch.sh` lancé depuis le dépôt passe la main à `~/Jarvis`.

### Ménage : Jarvis sans l'héritage de DynaStasis
- **Retirés** : l'ancienne interface Streamlit (encore lancée en arrière-plan par le lanceur, port 8510), les bots et collecteurs (Intervals.icu, Strava, ADB, exports bancaires), les piliers, le score hebdomadaire, la base de démo, la saisie détaillée des séances, l'image Docker et ses compose, les timers systemd de synchronisation, la section « Synchronisations » de la page Système et ~60 modules que l'API n'utilisait plus. `main.py` ne garde que `init-db`.
- **Base** : migration 034, qui supprime 36 tables vides et les 7 vues du score. Les migrations 001 à 033 sont fusionnées dans `db/schema.sql` (454 lignes au lieu de 1 120) ; une base neuve reçoit aussi `db/donnees_initiales.sql`. Une base existante doit être en version 33 au moins. Un test vérifie qu'une base migrée et une base neuve ont la même structure.
- **Dépendances** : il ne reste que FastAPI, Uvicorn et Requests (plus de Streamlit, pandas, numpy, plotly, openpyxl ni sqlite_web).
- **Réglages** : `config/user.toml` disparaît, le fuseau horaire se règle avec `JARVIS_FUSEAU` ; `.streamlit/secrets.toml` n'est plus lu.
- **Docs** : README, architecture et installation réécrits ; `CLAUDE.md` pour l'IA qui modifie Jarvis ; captures, FAQ, configuration, CONTRIBUTING et audit retirés.

### Discussion : Jarvis agit, et garde l'historique
- Dans le chat, « j'ai un rdv médical aujourd'hui à 16h, mets à jour le planning » : Jarvis (Claude Haiku) ajoute le rendez-vous (puis l'agenda, app Calendrier) et refait le plan du jour autour. Il sait aussi ajouter une tâche (« rappelle-moi d'appeler le garage vendredi ») et refaire le plan d'un jour. Un rendez-vous ajouté un jour qui a déjà un plan le fait refaire. Le compte rendu (« ✓ Rendez-vous ajouté… ») s'affiche sous la réponse, et une action renvoyée deux fois n'est pas refaite.
- Historique : chaque échange est ajouté au fichier Markdown du jour, `<dossier Obsidian de Jarvis>/Discussions/AAAA-MM-JJ.md` (par défaut `~/Obsidian-prep/Jarvis`), avec ses sources.
- Planificateur : refaire le plan en cours de journée ne replace plus une tâche dont une session est déjà passée (la fiche du matin revenait le soir).

### Objectifs : la semaine, les tâches en trois colonnes ; accueil épuré
- La page Objectifs commence par la **semaine** (lundi à dimanche, 6 h – 22 h) : rendez-vous de l'agenda et sessions du planificateur dans la grille horaire, tâches à échéance en haut de chaque jour, trait de l'heure actuelle, bouton « Planifier ma journée ». Le calendrier du mois reste sur la page Agenda.
- Dessous, les **tâches en trois colonnes** sur tablette et ordinateur (en retard et aujourd'hui, prochainement, sans date et terminées), la note du jour à leur droite sur grand écran, puis les cartes d'objectifs et leurs courbes, sport et école d'abord.
- Les sessions du plan, renvoyées aussi par l'agenda (Radicale), n'apparaissent plus en double dans la semaine. Sport et École côte à côte sur tablette et ordinateur.
- L'accueil ne montre plus le plan, les rendez-vous, la date ni le logo au centre : « Aujourd'hui » et le cercle de Jarvis. La discussion (Claude Haiku) apparaît en bas quand on touche le cercle ; un second toucher ou Échap la referme. Le plan d'un autre jour s'ouvre avec `/agenda?date=`.
- Liste des tâches : un rechargement lancé avant une case cochée ne l'efface plus.
- Thème clair : le cercle central a un disque net, un contour et des graduations visibles ; la brume est peinte en orange plus soutenu et plus dense, au cœur plus net, au lieu d'être additionnée (elle formait un voile pâle et flou).

### Journal : aperçu du déjà rempli et jour sans sport
- En haut du journal, le bloc **« Déjà rempli »** donne un aperçu de ce qui est enregistré ce jour-là : travail, notions, sport, concentration, écran, sommeil et poids. Chaque carte remplie porte une **coche verte**.
- Case **« Pas de sport aujourd'hui (repos) »** dans la carte Sport, quand aucune séance n'est saisie. Une séance ajoutée ensuite, depuis le journal ou la note, l'annule. La carte Sport de l'accueil affiche « repos ».
- Migration 033 : `journal_quotidien.sans_sport`.

### Demande à Jarvis : Claude répond sur tes notes
- La discussion de la page Aujourd'hui répond aux vraies questions : « quand ai-je décidé de garder Dawn ? », « qu'est-ce que je dois faire demain ? », « différence TCP/UDP d'après mon cours AI05 ? ». Claude (Haiku, 5 à 10 s) répond à partir de la mémoire de Jarvis (note, décisions, journal, séances, résumés de semaine, tâches faites), de l'état du moment (tâches avec leur priorité, rendez-vous, cours et plan d'aujourd'hui et de demain, objectifs, projets, cours) et des notes Markdown du coffre Obsidian liées à la question. Il cite ses sources sous la réponse.
- Les 6 derniers échanges sont envoyés avec la question, pour les questions de suite. Les ordres de navigation (« ouvre sport ») restent traités sans IA. Si Claude est coupé ou ne répond pas, le compagnon répond comme avant, sans IA.

### Résumé de la semaine écrit par Claude
- Bloc **« Résumé de la semaine »** en haut de la page Bilan. Claude (Sonnet) écrit les sections En bref, Fait, Décidé, Appris, Corps, Ce qui a glissé et Semaine prochaine, uniquement à partir des faits de la semaine : note du jour, décisions, idées et choses apprises validées, tâches faites et en retard, journal, séances. On navigue de semaine en semaine, et le bouton écrit ou réécrit le résumé.
- Écrit tout seul le dimanche à partir de 20 h, ou rattrapé ensuite si le PC était éteint. Ne tourne qu'avec le lanceur (`JARVIS_QUOTIDIEN=1`).
- Copié dans Obsidian : `Jarvis/Résumés/AAAA-Sxx.md`. Le dossier vient de `JARVIS_OBSIDIAN` (par défaut `~/Obsidian-prep/Jarvis`).
- Migration 032 : table `resumes_semaine`. API : `GET`/`POST /cerveau/resume?semaine=`. L'appel à Claude est rendu générique (`ia.appeler`).

### Planificateur : Jarvis place tes tâches dans ta journée
- Bouton **« Planifier ma journée »** (page Aujourd'hui et page Agenda) : les tâches ouvertes sont placées dans les créneaux libres entre 8 h et 22 h. Les repas (12 h – 13 h, 19 h – 20 h), les rendez-vous (Calendrier et note du jour) et les tâches à heure fixe sont évités, avec 10 min de battement. Les plus urgentes passent d'abord : en retard ou pour aujourd'hui, puis 3 jours, puis 14 jours, puis plus tard, puis sans date ; la priorité départage.
- Durée lue dans la tâche (« ~2h », « (1 h 30) », durée de la note du jour), 30 min par défaut. Une tâche longue est coupée en sessions de 2 h au plus. Les examens ne sont pas placés.
- Les sessions arrivent dans l'app **Calendrier** (agenda « Agenda », titre « ▸ … »). Refaire le plan remplace les sessions à venir ; une session retirée (croix, page Agenda) n'est plus replacée ce jour-là.
- **Emploi du temps** : les cours d'un `.ics` exporté (dossier `~/.config/jarvis/emploi-du-temps/`, hors dépôt) sont évités, répétitions hebdomadaires comprises. Les tests n'y touchent jamais (`JARVIS_EDT`).
- Migration 031 : table `plan_creneaux`. API : `GET`/`POST /plan?date=`, `DELETE /plan/creneaux/{id}`.

### Note du jour : Claude trie le texte libre (second cerveau, étape 2)
- **Claude trie la note** : le texte que la syntaxe ne reconnaît pas part chez `claude -p` (Haiku, sans outil ni MCP), un seul appel par ajout. Il propose tâches, devoirs, rendez-vous, décisions, idées, choses apprises, **séances** et **mesures**. Chaque champ est vérifié côté Python ; rien n'est écrit sans validation. `JARVIS_IA=0` coupe Claude, et la note marche alors comme avant.
- **Séances depuis la note** : une séance décrite est une séance faite (« ce matin street workout 45 min, 4x10 pompes »). Une fois validée, elle va dans `journal_seances` (page Sport), avec sa catégorie, sa durée et ses exercices ; elle s'annule.
- **Mesures depuis la note** : poids, lever, coucher, sommeil et temps d'écran vont dans le journal du bon jour (le sommeil est recalculé). L'annulation remet la valeur d'avant.
- Bouton **« Demander à Claude »** pour relancer le tri (2 essais automatiques par bloc). Une proposition triée par Claude porte l'étiquette « trié par Claude ».
- Migration 030 : types `seance` et `mesure`, colonnes `propositions.details` (JSON) et `origine`, `note_blocs.ia_essais`. Les tests (pytest et e2e) n'appellent jamais Claude.

### Agenda et école
- **Nouvelle page Agenda** (`/agenda`, menu Ctrl+K) : le mois en grand avec rendez-vous, examens, devoirs et tâches dans chaque case (des points sur téléphone).
- **Devoirs et examens dans les tâches** : ils apparaissent dans la liste et le calendrier des tâches, avec un badge « Examen · AI03 » ou « Devoir · RV01 ».
- **Page École** : bloc « Plan de révisions », avec le lien vers le plan complet, les séances faites sur le total et les séances du jour.
- Les tests (pytest et e2e) ne lisent plus les plans de révisions personnels (`JARVIS_REVISIONS` pointe vers un dossier vide).

### Audit de code, P1 (nettoyage)
- **Corrigé** : les soldes Linxea de la page Finances (Streamlit) restaient vides ; `finance_viz.py` importait un module absent (`core.finance_collector`) et taisait l'erreur. L'erreur est maintenant journalisée ; test ajouté.
- **Retiré** : l'ancienne page mobile de saisie de séance (PWA servie par l'API sur `/`) et ses routes `/api/workouts`, `/api/history`, `/api/exercises`, `/api/templates`. L'enregistrement d'une séance détaillée passe par `services.workouts.enregistrer`, toujours testé.
- **Retiré** : code mort vérifié (8 fonctions Python, `Messages.tsx`, 7 `export` inutiles).

### Ajouté (iPhone)
- **Widget des tâches du jour** (Scriptable, `scripts/scriptable/jarvis-taches.js`) : tâches du jour et en retard, toucher une tâche la coche, toucher le widget ouvre la page Objectifs. Voir `docs/widget.md`.

### Ajouté (agenda local)
- **Agenda Radicale** (CalDAV, sur le PC) : les tâches hors objectif vont dans la liste « Jarvis » de l'app Rappels de l'iPhone, synchronisées dans les deux sens (cocher, renommer, dater, supprimer, créer) ; un agenda « Agenda » est créé pour l'app Calendrier. Démarré par le lanceur, accessible par Tailscale. Migration 027 (`agenda_taches`). Voir `docs/agenda.md`.
- **Liste « École » dans Rappels** : devoirs et examens (« Examen AI03 · … ») synchronisés dans les deux sens, comme les tâches. Migration 028.
- **Rendez-vous dans la note du jour** : « rdv dentiste jeudi 14h » devient une proposition « Rendez-vous » (jour, heures retouchables) ; validée, elle va dans l'agenda de l'iPhone. Migration 029.
- **Rappel du soir à 21 h 45** (app Rappels) : remplir la journée dans Jarvis (champs vides) et ce qui arrive le lendemain.
- **Liste « Objectifs » dans Rappels** : tâches des objectifs actifs ou en pause, nom de l'objectif dans les notes, deux sens.
- **Séances de révision quotidiennes** : chaque jour, les séances du plan (`data/revisions/*.json`) deviennent des tâches du jour, envoyées dans la liste « École ».
- **Rendez-vous de l'agenda dans Jarvis** : ceux du jour en haut de la page Aujourd'hui, et dans la vue Calendrier des tâches (repère vert par jour, liste du jour choisi avec horaire et lieu). Récurrences dépliées par Radicale, heures dans le fuseau configuré. API `GET /api/v1/agenda/evenements?debut=&fin=`.

### Ajouté (note du jour et objectifs)
- **Tâches refaites (page Objectifs)** : cercle à cocher avec retour visuel (la tâche reste un instant barrée puis rejoint « Terminées ») ; sections En retard (bouton « Reporter » : aujourd'hui, demain, lundi prochain ou une date), Aujourd'hui, Prochainement (par jour), Sans date, Terminées.
- **Ajout rapide avec date reconnue à la frappe** : « demain », « vendredi », « dans 2 jours », « le 12/01 »… sont surlignés dans le champ et deviennent l'échéance, montrée en badge modifiable ; la date quitte le titre à l'ajout. Même analyse que la note du jour (`GET /api/v1/cerveau/date`).
- **Vue calendrier** des tâches : le mois avec un point par tâche, le jour choisi montre ses tâches et permet d'en ajouter une à cette date.
- **Note du jour dans la page Objectifs** sur grand écran (ordinateur, iPad paysage), en colonne à droite ; une tâche validée apparaît aussitôt dans la liste.
- `PATCH /api/v1/taches/{id}` accepte `date_echeance` (reporter ; null l'enlève), `fait` devient facultatif.
- **Note du jour** : l'étiquette (« À qualifier », « Devoir »…) passe au-dessus du texte, qui prend toute la largeur ; Valider, Modifier et Refuser sur une même ligne.
- **Retoucher une proposition** : bouton « Modifier » sur chaque proposition à valider (titre, échéance, durée, priorité, axe, type). Les retouches partent avec « Valider » ; « Fermer » les abandonne.
- **Devoirs et examens depuis la note** : préfixes `Devoir:` et `Examen:` (aussi en liste : « Devoirs : » puis des éléments). Ils vont sur la page École, rattachés au cours dont le code est dans le titre ; la date est obligatoire (champ date proposé à la validation si elle manque).
- **Tâches dans Objectifs** : section « Tâches » en haut de la page Objectifs (tâches de la note et ajoutées à la main, hors objectif) ; `#mot` dans la note ou la liste « Objectif » à la validation range une tâche dans un objectif. API `GET/POST /api/v1/taches`. Migration 026 (`propositions.genre`, `propositions.objectif_id`).

### Modifié (journal)
- **Lever le matin, coucher le soir** : le coucher d'une journée est celui du soir même (avant : la veille au soir). Le sommeil d'une nuit reste compté le jour du réveil (coucher de la veille → lever du jour) ; enregistrer un jour recalcule aussi la nuit suivante. Migration 025 : chaque ancien coucher passe sur la veille, les durées de sommeil déjà calculées ne changent pas.

### Ajouté (refonte tactile : iPhone 17 et iPad Air 13")
- **Trois mises en page de l'accueil** : téléphone (une colonne), tablette (iPad portrait : cercle et discussion côte à côte, cartes en 3 × 2), HUD au nombre d'or seulement sur écran large et haut (iPad paysage, ordinateur), variante Tailwind `hud:`.
- **Barre d'onglets** en bas sur iPhone (Aujourd'hui, Journal, Chrono, Sport, Plus).
- **Mode app** : manifeste web et réglages Apple, Jarvis s'installe sur l'écran d'accueil et s'ouvre en plein écran.
- **Toucher** : zones sûres (encoche, barre d'accueil), champs à 16 px (plus de zoom de Safari), cibles de 44 px (classe `compact` réservée à la souris), survols réservés aux souris, cases à cocher et leurs lignes entières touchables, balayage dans les carrousels, écran gardé allumé pendant un chrono.
- **Contrôles d'écran** (`e2e/ecrans.spec.ts`) sur ordinateur, iPhone 17, iPad portrait et paysage (WebKit en CI) : aucun débordement, champs ≥ 16 px, cibles ≥ 44 px, aucun chevauchement sur l'accueil, captures par page.

### Corrigé (refonte tactile)
- Pages Sport, École et Pilote coupées à droite sur iPhone (Sport : 653 px pour 402) : les grilles sans colonnes définies s'élargissaient jusqu'à leur contenu ; elles prennent `grid-cols-1`. Le contrôle d'écran cherche désormais les éléments qui sortent de l'écran (la page coupe le débordement, la largeur de défilement ne voyait rien). Courbes : étiquettes min et max qui se chevauchaient.
- Onglets du bas lents : l'onglet s'allume au toucher, navigation sans animation. (Un écran de chargement `loading.tsx` a été essayé puis retiré : il cassait les changements de jour du Journal et laissait les formulaires inactifs un instant.) La **Note du jour** entre dans le menu et dans la barre d'onglets (à la place de Chrono, toujours dans « Plus »).
- Accueil qui débordait sur iPhone (419 px pour 402) et iPad portrait (1503 px) à cause du canvas de la nébuleuse ; cartes qui chevauchaient la discussion sur iPad portrait ; carrousel écrasé hors HUD.
- Tests e2e : saisies perdues sous WebKit quand on tapait avant l'hydratation de React (marqueur `<html data-pret>`).

### Ajouté (second cerveau, étape 1)
- **Note du jour** (`/note`, pas encore dans le menu) : on écrit en vrac, Jarvis découpe la note en blocs et propose tâches, décisions, idées et choses apprises (cases `- [ ]`, préfixes, `@axe`, `+projet`, durées, priorités `!!`, dates en français). Sans IA. Valider écrit la tâche dans `taches` (devoir si `@etudes` daté) ou dans la to-do du projet ; tout s'annule. Idempotent (empreinte par bloc). API `/api/v1/cerveau`, migration 024 (`notes_jour`, `note_blocs`, `propositions`, `actions`), antisèche `docs/cerveau.md`, crédit dans `NOTICE`.

### Ajouté (Jarvis, cartes vivantes)
- **Objectifs suivis automatiquement** : séances de sport par semaine, sommeil par nuit, concentration par jour, temps d'écran par jour (au plus). Avancement calculé sur 7 jours à partir du journal, courbe sur 14 jours, cible réglable (page Objectifs, « Suivi automatique »). Temps d'écran saisi dans le journal (la synchro Android de l'ancienne interface est reprise si elle tourne).
- **Cartes de l'accueil** : Concentration avec tendance par rapport à la moyenne sur 7 jours et « Ajouter du temps » ; Sport qui défile entre phrases de tendance (heures de la semaine et évolution, % de séances par catégorie, heures sur 30 jours, sommeil moyen), courbe de poids et courbe de sommeil ; École avec les devoirs du plus proche au plus lointain ; Objectifs qui défilent (mini-courbe et phrase par objectif) ; NLH avec les prochaines tâches et le compte fait/total ; Remplir ma journée avec les 6 champs cochés. Défilement toutes les 5 s, en pause au survol ou au focus, arrêté par les points, jamais automatique avec « moins d'animations ».
- **To-do du projet perso**, importée une fois, cochable dans Projet perso. Migration 023.

### Corrigé
- Docstrings de l'API mal placées par l'audit (fonctions sans annotation de retour) : remises sur les bonnes fonctions.

### Ajouté (Jarvis, fin de la refonte)
- Page **Système** (`/systeme`) : état de la base (version, taille, contrôle d'intégrité rapide, nombre de lignes par table), bouton « Sauvegarder maintenant » (copie vérifiée par `scripts/backup_db.py`, rotation sur 14), liste des sauvegardes, état des synchronisations, fuseau et versions. `DYNASTASIS_SAUVEGARDES` choisit le dossier (les tests utilisent un dossier jetable). Plus aucune page « bientôt » : la route générique est retirée.
- Audit complet : `docs/AUDIT-2026-12.md` (notes, constats, plan d'action) ; protection CSRF et DNS rebinding du relais, en-têtes de sécurité, dépendances à jour, commentaires de contrat sur les fichiers critiques.

### Ajouté (Jarvis, étape 3)
- Page **Sport** (`/sport`) : temps de sport, séances et kiné (à part) sur 7 et 30 jours, minutes par catégorie, courbes SVG du poids et du sommeil sur 14 jours, ajout rapide d'une séance (qui s'ajoute aux séances du jour) et suppression. API `sport`, `sport/seances`. Plan : `docs/plan-etape3.md`. Depuis la palette Ctrl+K, la navigation se fait en fondu.
- Page **Projet perso** (`/projet-perso`) : NLH en premier (avancée du jour et pourcentage enregistrés dans le journal, courbe et historique sur 90 jours), liens rapides ouverts dans un nouvel onglet modifiables depuis la page (adresse en `https://` obligatoire), notes datées ; autres projets avec objectif lié, phases et tâches à cocher, statut. Migration 020 : `projet_liens`, `projet_notes`.
- Page **Pilote** (`/pilote`) : programmes cadets (pays, financement, date limite, conditions) avec badge « Clôture dans N j » sous 14 jours (même règle que le compagnon), statut en un clic (étape suivante) ou au choix, programmes refusés ou fermés masqués par défaut, étapes par programme, parcours général, liens utiles par catégorie (Pilotest, CEMPN…). Ajout de programmes, d'étapes et de liens. Aucune migration.
- Sport : catégorie **Piscine** (comptée comme du sport).
- Page **École** (`/ecole`) : cours du semestre (ajout, « en cours »), devoirs à rendre et examens rattachés à un cours, avec échéance (« Aujourd'hui », « Demain », « En retard ») et note d'examen ; ils sont des tâches, donc rappelés par Jarvis dans les tâches du jour. Notions apprises des 30 derniers jours, reprises du journal. Migration 021 : `taches.cours_id`, `taches.genre`, `taches.note_obtenue`.
- Page **Finances et budget** (`/finances`) : budget mensuel par catégorie (plafond modifiable, barre et reste, dépassement en rouge), saisie de dépenses, revenus et objectif d'épargne du mois, épargne du mois (revenus − dépenses) et épargne placée (soldes des comptes existants), navigation de mois en mois. Tous les montants sont en **centimes entiers** (saisie « 12,50 » convertie sans virgule flottante). Aucune connexion bancaire. Migration 022 : `budget_categories`, `budget_depenses`, `budget_mois`.
- Page **Bilan** (`/bilan`) : 7 ou 30 jours glissants, avec un résumé en une phrase, la concentration et le sport par jour (histogrammes SVG maison), le sommeil et le poids (courbes), l'évolution par rapport à la période précédente (écrite en toutes lettres), l'avancement des objectifs actifs et les dépenses du mois par catégorie. Chaque graphique a un résumé texte pour les lecteurs d'écran. Aucune dépendance de graphiques ajoutée, aucune migration.

### Ajouté (Jarvis, étape 2)
- Page **Objectifs** (`/objectifs`) : objectifs rangés par domaine (projet perso, sport, école, finances, pilote, autre), barre d'avancement, badge « En retard » / « Dépassé » (mêmes règles que le compagnon), tâches dépliables (cocher, ajout rapide, suppression annulable), fenêtre « Nouvel objectif ». Migration 018 : `objectifs.domaine` ; les anciens objectifs sont rangés d'après leur pilier.
- Page **Concentration** (`/concentration`) : chrono et **minuteur Pomodoro** (25/5, 50/10, 90/20 ou perso, pause longue de 15 min toutes les 4 séances, compteur de cycles, « Passer la pause »). État gardé côté serveur (migration 019, table `minuteur_etat` ; migration 018 : `focus_sessions.domaine`, `objectif_id`, `debut_ts`) : rien ne dérive, tout survit à un rechargement ou à un onglet en arrière-plan ; une séance finie pendant que l'onglet dormait est close à son heure exacte. Seules les séances de travail sont enregistrées dans `focus_sessions` et ajoutées au `focus_min` du journal (fusion, plafonné à 24 h). Horloge à plaquettes qui basculent et couronne de 60 tirets qui s'allument (vert pendant les pauses), son doux en fin de phase (Web Audio), notification système demandée au premier démarrage, temps restant dans le titre de l'onglet, raccourci Espace. Sans animation si le système le demande.
- API `/api/v1` : `objectifs`, `objectifs/{id}`, `objectifs/{id}/taches`, `taches/{id}`, `concentration` (+ `demarrer`, `arreter`), `minuteur` (+ `demarrer`, `pause`, `reprendre`, `passer`, `arreter`).

### Ajouté (Jarvis, vue HUD)
- Page Aujourd'hui sur un seul écran : grille au nombre d'or (1 : 1,618 : 1), cartes-onglets dans les colonnes, cercle galaxie animé, discussion avec Jarvis intégrée. Menu caché (palette Ctrl+K, bouton en haut à gauche, « ouvre sport » à Jarvis). Journal en page (`/journal`). Transitions directionnelles (API View Transitions) et retour par Ctrl+Z, Alt+← ou le bouton du navigateur.

### Corrigé
- Tests e2e : la base de test est vraiment remise à zéro à chaque lancement (le chemin supprimé pointait hors du dépôt).
- Chrono : « Pause » puis « Reprendre » dans la même minute ne plante plus (contrainte d'unicité de `focus_sessions`).
- Jarvis, relecture de l'étape 1 : un nombre illisible (ex. « 72,4kg ») est refusé au lieu d'effacer la valeur enregistrée ; contrastes WCAG AA (accent du thème clair, pastille du thème sombre) ; boutons « Veille / Lendemain » pour remplir un autre jour (`/?date=AAAA-MM-JJ`) ; les pages à venir annoncent la bonne étape ; message sport « depuis 30 jours ». Règles Web Interface Guidelines : zone sûre iPhone pour le bouton rond, `theme-color`, survol des boutons, options de liste lisibles en sombre.

### Ajouté
- Jarvis, refonte étape 1 : interface web `web/` (Next.js 15, Tailwind 4, style verre clair et sombre, police Manrope) avec menu par domaine, page Aujourd'hui, bouton rond central et barre de discussion ; relais `/api/jarvis/*` qui garde le jeton côté serveur. API `/api/v1` (`src/api/jarvis.py`) : journal du jour (fusion des champs), configuration, compagnon. Compagnon niveau 1 (`src/jarvis/`) : relances sans IA (journée d'hier incomplète, rappel du soir, pause sportive hors kiné, sommeil court, objectifs en retard, tâches du jour, dates limites Pilote). Tests Python et Playwright (ordinateur et téléphone), workflow `web.yml`.
- Jarvis : programmes cadets européens, liens utiles Pilote, séances de sport par catégorie (migration 017).
- Jarvis : pages Journal et Pilote (migrations 015 et 016).
- Bascule entre machines fiabilisée (`scripts/handoff.py bascule`, appelé par `stop_peer.sh` et le bouton « Basculer ici »). Streamlit **et** l'API sont désormais arrêtés/démarrés ensemble (`DYNASTASIS_CONTAINERS`) ; avant tout démarrage local : synchro Syncthing vérifiée par l'API (scan forcé, pair à 100 %), sha256 de la base identique des deux côtés, `integrity_check`, aucun `-wal` résiduel, aucun nouveau `sync-conflict`. Le même contrôle protège le démarrage et l'extinction (une base non saine n'est jamais propagée). Cause traitée : corruptions « malformed » à chaque arrêt/allumage d'un PC (fichier remplacé par Syncthing sous un conteneur ouvert ou à côté d'un `-wal` périmé ; étape hôte du timer `dynastasie-sync` qui écrivait dans la base d'un PC non actif).
- Temps d'écran ADB : quand le téléphone n'annonce pas son service mDNS, repli par balayage des ports 30000-50000 de l'hôte configuré (`SAMSUNG_ADB_HOST`) puis `adb connect`, avant l'ancien repli sur le port 5555 (inexistant avec le débogage sans fil d'Android 11+). Le port de jumelage est déconnecté s'il ne donne pas d'appareil.
- Bouton *Sync Écran* fiabilisé : en conteneur, demande déposée dans `data/` et traitée sur l'hôte par `dynastasie-logos.path` (`scripts/handle_logos_request.sh`), car le mDNS ne passe pas le réseau pont ; sinon sous-processus avec délai. Un échec ADB n'est plus affiché comme un succès, et la synchro alimente `sync_checkpoints` et `logs_systeme`. Correctif : `logs_systeme.timestamp` est écrit à l'heure locale configurée (il était en UTC dans le conteneur, 1 h de retard).
- Vigueur : onglet Charge & Récupération réduit à la courbe CTL/ATL/TSB (pauses du système en bandes ambre) et au macro-cycle avec ses jalons cochables, tâches de l'objectif Forge désigné par `vigueur.macro_cycle_objectif`. Onglet Performances, mode téléphone, flux de séance en direct, 5 métriques, 4 mini-graphiques et temps d'écran supprimés. Log Workouts : saisie après coup avec les fonctions de la PWA (templates, exercices statiques et lestés, EMOM avec temps par minute, côté D/G, séries vides ignorées, numéro et volume à l'enregistrement) ; édition d'une séance en conservant son identifiant. Migration 012 (`workout_session_sets.side`), migration 013 (index des séances : la requête « Préc. » passe de 38 s à quelques millisecondes). Compteur d'entraînements : les activités Intervals.icu comptent après la date de départ.
- PWA de séance mobile (`src/api/`, service `api` de docker-compose) : API FastAPI protégée par jeton (`JARVIS_API_TOKEN`), `POST /api/workouts` atomique et idempotent, `GET /api/history`, `GET /api/exercises` (colonne « Précédent »), page installable avec brouillon hors ligne. Migration 008 : `workout_sessions.client_uuid`, `workout_session_sets.rpe`. Nouveau type de série `D` (drop). `GET /api/templates` : démarrage d'une séance depuis un template, exercices choisis dans la bibliothèque ; un exercice inconnu est refusé sauf création explicite. Réglages poids du corps (enregistré par séance, repris de la dernière séance si vide) et taille. Saisie rapide : « Préc. » copiable, barre − / + sans clavier, colonne « Lest » pour les exercices au poids du corps (formule choisie à la création), exercices statiques en secondes (`exercise_library.unit`). EMOM d'une minute par série : bloc multi-exercices personnalisé (durée totale multiple du nombre d'exercices) ou issu d'un template, barre de temps par ligne, temps mis pour faire les reps (`workout_session_sets.duration_s`), bips aux secondes 57-58-59 puis bip différent à 60. Interface sobre sans pictogrammes, menus déroulants. Migration 009. Séries validées stockées mais masquées (résumé + « Voir »), retrait des séries non validées, envoi des seules séries validées, fenêtre de fin « Entraînement #X / Volume Y kg » (`number` et `volume_kg` dans la réponse de `POST /api/workouts`). Migration 011 et `python main.py training-counter` : numéro d'entraînement aligné sur un compteur externe (point de départ local), synchro Intervals.icu enregistrant chaque activité (`intervals_activities`). Migration 010 : `exercise_library.bw_fraction` (0.7 pour les pompes) et `rep_factor` (1.0) dans le volume ; `scripts/suggest_rep_factor.py` propose un coefficient sur les données de l'utilisateur. Correctif : « Préc. » ignore les séances sans série validée. Temps d'entraînement au journal : `workout_sessions.duration_min` et `vigueur_entries.workout_min` (non écrasée par Intervals.icu), pris en compte par le score et le graphique d'entraînement.
- `scripts/handoff.py` et service systemd `dynastasie-handoff` : à l'extinction, arrêt du conteneur local, attente de la synchronisation Syncthing puis démarrage sur l'autre machine ; au démarrage, lancement local seulement si l'autre machine est joignable, arrêtée et synchronisée, sinon attente de confirmation (notification à l'ouverture de session). Installé par `scripts/systemd/install.sh`. Limite constatée le 10/11 : Syncthing étant un service utilisateur, il n'est pas disponible à l'extinction ni avant l'ouverture de session, donc le passage automatique s'abandonne (sans risque) ; la reprise fiable passe par le bouton « Basculer ici ».
- Migration 007 : suppression de la table historique `cours_utc` (contenu déjà copié dans `cours_ecole`).
- `python main.py documents import|export|list` et table `documents` (migration 006) : notes et rapports markdown stockés dans la base, hors historique git.
- Résonnance → Notes pour trop tard → « Chantiers & RETEX » : chantiers d'introspection (RETEX, chantier psy, exercice, écueil, défi relationnel, qualité, défaut), rattachés à une personne ou à soi, avec statut et entrées de suivi datées (tables `npt_chantiers`, `npt_chantier_entrees`).
- `python main.py seed-demo` : base de démonstration entièrement fictive (semaines, habitudes, focus, sport, temps d'écran, finances, objectifs, projet à phases, plan de profil), idempotente, avec garde-fous contre l'écrasement d'une base réelle.
- `DYNASTASIS_DB` : chemin de base configurable ; `docker-compose.demo.yml` pour essayer l'application sans rien configurer.
- `config/user.toml` (modèle `user.toml.example`) : fuseau horaire, piliers actifs, modes, seuils et poids du score, critère « engagement » (libellé et activation), widget externe facultatif.
- Migrations `.py` (`apply(conn)`) en plus des migrations SQL.
- Documentation publique : README, `docs/` (installation, configuration, piliers, architecture, FAQ), CONTRIBUTING.
- `python main.py sync` : lance chaque source configurée dans un sous-processus isolé (délai, code de retour agrégé), journal JSON dans `data/logs/sync.log`, statut par source (`sync_checkpoints`, `logs_systeme`) affiché dans *Système → Synchronisation* (migration 005).
- `scripts/backup_db.py` et timer systemd `dynastasie-backup` : sauvegarde quotidienne rotative de la base ; documentation de restauration.

- Registre de piliers (`src/pillars/`) : navigation, commandes CLI (`python main.py --help`) et sources de synchronisation en dérivent ; ajouter un pilier ne touche plus `main.py` (voir `docs/piliers.md`).
- Couches `src/repositories/` (SQL) et `src/services/` (règles métier), avec leurs tests (+60 tests, couverture 64 %).

### Modifié
- `scripts/sync_conteneur.sh` : le conteneur synchronise sans `logos` (`sync --skip`, ou `DYNASTASIS_SYNC_SKIP`), `logos` tourne sur l'hôte où l'ADB retrouve le téléphone par mDNS ; `SAMSUNG_ADB_MDNS=1` remplace l'IP fixe.
- Les vues `resonance`, `vigueur` et `forge` sont découpées en paquets (un module par onglet) ; le SQL et les calculs en sortent. Aucun changement visuel.
- `python main.py sync` ignore les sources des piliers désactivés dans `[piliers] actifs`.
- Seuil de couverture de la CI : 7 % → 60 %.
- `core/projets.py` et `core/system_engine.py` deviennent `services/projets.py` et `services/semaines.py`.
- Le timer systemd lance `main.py sync` (toutes les sources) via `scripts/sync_conteneur.sh`, qui ne fait pas échouer l'unité quand le conteneur est arrêté.
- Les deux modes deviennent des codes configurables (migration 004 : levée des contraintes `CHECK`, conversion des anciennes valeurs vers les codes de la configuration).
- Le critère propre à l'auteur devient le critère générique « engagement » : tag `FORGE_ENGAGEMENT`, colonnes `focus_engagement_min`, `jours_engagement_semaine`, `forge_drill_engagement`, `plan_drill_engagement`, `forge_jours_engagement_mois` (migration 004).
- Les seuils du score ne sont plus codés dans les vues SQL : ils viennent de `score_config` / `modes_config`.
- `docker-compose.yml` : le fichier de secrets est facultatif ; `./config` est monté en lecture seule.
- `today_paris` / `now_paris` deviennent `today_local` / `now_local` (fuseau configurable).

### Corrigé
- `python main.py logos` (et la synchro) signale clairement l'échec d'ADB : message `[ÉCHEC ADB]` et code de retour 1, au lieu d'un « ok » qui réutilisait le cache sans le dire.
- ADB : le téléphone jumelé est d'abord retrouvé par mDNS (indépendant du réseau), l'IP `SAMSUNG_ADB_HOST` n'est plus qu'un repli et devient facultative en local.
- Petits graphiques 7 j de Vigueur : étiquettes « jj/mm » en axe catégoriel (elles s'affichaient « Mar 2010 »).

### Supprimé
- Widget audio externe de la barre latérale (réactivable via `[interface] widget_url`).

## Avant la mise en public

- Secrets hors dépôt (`secrets.env`), lockfile `pip-compile`, Dependabot, CI GitHub Actions, Python 3.12.
- Contenu personnel déplacé en base (`profil_contenu`), historique git assaini.
- Migrations numérotées (`PRAGMA user_version`), tests du scoring, du gel hebdomadaire, des habitudes et du focus, couverture dans la CI.
- Onglet « Projets en cours » (projets, phases, tâches).

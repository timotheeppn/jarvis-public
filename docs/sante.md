# Données de l'app Santé (iPhone)

Export : app Santé → photo de profil → *Exporter toutes les données de santé*. Le zip contient des données de santé : il reste sur la machine, hors du dépôt et des dossiers synchronisés.

```bash
env/bin/python scripts/import_sante.py export.zip --base chemin/jarvis.db --a-blanc   # compte, n'écrit rien
env/bin/python scripts/import_sante.py export.zip --base chemin/jarvis.db             # importe
env/bin/python scripts/import_sante.py --annuler --base chemin/jarvis.db              # retire tout l'import
```

La base doit être à jour (`main.py init-db`), et sauvegardée avant (`scripts/backup_db.py`). Le script n'affiche que des nombres, jamais une valeur mesurée.

## Règles

- **Une valeur par jour et par mesure** (`sante_jours`), avec son unité et sa source, au jour de l'heure locale. L'export écrit toutes ses heures avec le décalage du jour où il est fait : elles sont converties, sinon l'été est décalé d'une heure.
- **iPhone et montre** (pas, distance, calories, exercice) : heure par heure, seule la source qui a le plus compté est gardée. Deux appareils ne sont jamais additionnés sur la même heure. Une mesure à cheval sur deux heures est partagée selon le temps passé dans chacune.
- **Cœur au repos, variabilité, VO2 max** : moyenne des relevés du jour.
- **Nouvel export** : il complète et corrige. Un export plus ancien ne remplace pas les valeurs d'un plus récent.
- **Séances** (`journal_seances`) : rien n'est ajouté un jour où du sport, ou « pas de sport », est déjà noté à la main (le kiné ne compte pas). Une sortie notée par la montre et par une application n'est prise qu'une fois. La note finit par « (app Santé) ».
- **Pesées** : la dernière du jour, seulement si le jour n'a pas de poids.
- **Annulation** : `sante_journal` garde la trace de chaque écriture dans le journal. Une séance ou une pesée corrigée ensuite à la main reste. Une séance importée puis supprimée ne revient pas au prochain import.

Pas importés : sommeil (temps au lit surtout), tracés GPS, relevés à la minute. Règles et calculs : `src/services/sante.py`.

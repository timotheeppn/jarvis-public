# Banque (Enable Banking, lecture seule)

Jarvis peut lire les **soldes** et les **opérations** de tes comptes bancaires, et ranger chaque
débit dans une catégorie du budget de la page Finances. Il ne fait **jamais** de virement : l'accès
est en lecture seule (service « AIS » de la directive européenne DSP2).

Le code est dans `src/services/banque.py` ; les tables sont `banque_connexions`, `banque_comptes`
et `banque_transactions` (`db/migrations/040_banque.sql`).

## Pourquoi Enable Banking

Les banques n'ouvrent leur API qu'à des prestataires agréés. Enable Banking est un agrégateur agréé
dont l'usage personnel est gratuit : seuls les comptes que tu relies toi-même sont lisibles
(« restricted production »). GoCardless (ex-Nordigen) n'accepte plus de nouveaux comptes depuis
juillet 2025.

## Mise en place (une fois, sur la machine où tourne Jarvis)

1. **Clé privée et certificat** (ils ne quittent jamais la machine ; les sauvegardes de
   `~/.config/jarvis/` les contiennent) :

   ```bash
   umask 077
   openssl genrsa -out ~/.config/jarvis/enablebanking.pem 4096
   openssl req -new -x509 -days 3650 -key ~/.config/jarvis/enablebanking.pem \
     -out ~/.config/jarvis/enablebanking.crt -subj "/CN=jarvis"
   ```

2. **Application** : crée un compte sur enablebanking.com, puis dans le Control Panel →
   *Applications* → nouvelle application :
   - environnement **Production** (une application de bac à sable ne lit pas de vraies banques) ;
   - certificat : `~/.config/jarvis/enablebanking.crt` ;
   - adresse de retour (*redirect URL*) : l'adresse https de la page Finances de ton Jarvis,
     par exemple `https://<ton-pc>.<ton-tailnet>.ts.net/finances` ;
   - les autres champs demandés (description, e-mail, pages de confidentialité et de conditions)
     décrivent ton usage personnel.

   Note l'identifiant de l'application (*application id*).

3. **Activer l'application** : bouton *Activate by linking accounts* du Control Panel, puis relie
   chacune de tes banques. En mode restreint, seuls ces comptes-là seront lisibles.

4. **Réglages** dans `~/.config/jarvis/secrets.env` :

   ```bash
   BANQUE_APPLICATION=<identifiant de l'application>
   BANQUE_REDIRECTION=https://<ton-pc>.<ton-tailnet>.ts.net/finances
   # BANQUE_CLE=~/.config/jarvis/enablebanking.pem   (chemin par défaut)
   ```

   puis relance Jarvis (`scripts/jarvis-launch.sh restart`).

5. **Relier** : page Finances → *Relier une banque* → choisis ta banque → *Continuer vers la
   banque* → identifie-toi dans l'appli de ta banque et accepte le partage. La banque te renvoie
   sur la page Finances : les comptes apparaissent, avec leurs 90 derniers jours d'opérations.

## Au quotidien

- **Relève** deux fois par jour en tâche de fond (les banques limitent les accès faits sans toi,
  souvent à 4 par jour), ou tout de suite avec *Relever*. Seules les opérations comptabilisées sont
  lues ; une opération déjà lue n'est jamais ajoutée deux fois.
- **Ce qui en est tiré** : les débits du mois font les dépenses, les crédits les revenus (un
  salaire saisi à la main les remplace). Jarvis ne trie pas les achats par catégorie : l'appli
  Bankin' le fait déjà. **Virements entre tes comptes** : repérés seuls et comptés ni en revenu
  ni en dépense, quand le même montant sort d'un compte relié et arrive sur un autre en 4 jours au
  plus, ou quand la contrepartie (« POUR: … », « DE: … », « from … ») porte ton prénom et ton nom
  (virement vers un livret). Un nom cité seulement dans le motif ne compte pas. Pour le reste,
  *Grosses opérations du mois* → *Écarter* ce qui n'est ni une dépense ni un revenu.
- **Livrets** : la DSP2 n'oblige les banques à partager que les comptes de paiement. Beaucoup
  présentent le livret sans le rendre lisible (le journal note « compte … ignoré ») : son solde se
  saisit dans la section *Livrets* de la page Finances, ou se dit à Jarvis dans la discussion
  (« j'ai viré 150 € vers mon Livret A »), ce qui relance aussi une relève des comptes reliés.
- **Renouveler** : l'accord donné à la banque dure 180 jours au plus (moins si la banque l'impose ;
  la date s'affiche). À l'échéance, la relève signale une erreur : relie de nouveau la banque, les
  comptes et l'historique sont gardés.
- **Retirer** une banque ferme l'accès chez Enable Banking ; les opérations déjà lues restent.

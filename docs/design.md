# Design de Jarvis — mémoire

Thème par défaut : **Graphite & Lavande en mode clair**, blanc `#FAFAFA` et bleu lavande `#4F5BC4` (depuis le 23 décembre 2026, demande de Tim). Le thème d'origine, **Obsidienne & Ambre**, reste au choix ; il est inspiré de Linear, Raycast et Teenage Engineering : sombre, éditorial, mat. La structure ne change pas d'un thème à l'autre : grille 1 : 1,618 : 1, six domaines latéraux (du texte et de petits graphes, sans cartes ni icônes ; toute la zone est cliquable), Jarvis au centre, discussion en bas.

## Jetons (web/app/globals.css)

| Jeton | Ambre (base, dans `:root`) | Sauge | Rôle |
|---|---|---|---|
| `--fond-1` | `#0E0E10` | `#0F1110` | fond de page, neutre |
| `--verre` | `rgba(21,21,24,.85)` + flou 12 px | `rgba(22,25,23,.85)` | cartes |
| `--bord-verre` / `--bord-survol` | `rgba(255,255,255,.07)` / `.15` | `.06` / `.15` | bordures 1 px ; le survol précise la bordure |
| `--texte` | `#F4F4F5` | idem | texte principal |
| `--texte-doux` | `#8B8B94` | `#8B8F8C` | labels (le `#71717A` proposé ne passait pas l'AA en petit texte : 3,8:1) |
| `--accent` | `#D4A373` | `#84A98C` | **seul** accent : barres, bouton d'envoi, icônes actives, barres d'avancement |
| `--nebuleuse-1..3` | ambre doré, cuivre pâle, gris chaud | sauge, vert forêt, blanc chaud | teintes de la nébuleuse (triplets r, g, b) |

Contrastes mesurés sur les cartes : texte 16,6:1, labels 5,4:1, accent 8,1:1 (ambre), 7,0:1 (sauge). Le mode clair passe sur papier chaud `#F7F5F2` avec l'accent `#8A5A32` (5,5:1).

## Règles

- **Aucune lueur** : pas de `box-shadow` coloré, de `text-shadow` ni de `drop-shadow`. Des aplats mats et des contrastes nets.
- **Typographie** : Geist pour le texte, Geist Mono à chasse fixe pour les chiffres, compteurs et dates (`.valeur`, `.tabular-nums`, horloge). Les polices sont auto-hébergées par le paquet `geist` (aucun appel réseau).
- **Centre** : la nébuleuse (`Galaxie.tsx`, canvas) flotte sans cadre et déborde du cercle. Plus de cercle autour : `Reacteur.tsx` ne garde que le disque et la nébuleuse.
- **Accueil au choix** (page Personnalisation ou Ctrl+K, cookie `jarvis_accueil` lu côté serveur, `lib/accueil.ts`), pour PC et iPad en paysage :
  - **Jarvis** (`jarvis`, par défaut) : la nébuleuse au centre et six domaines en texte libre, ci-dessus.
  - **Nébuleuse et cartes** (`cartes`, `AccueilCartes.tsx`) : la nébuleuse entourée des 6 domaines de l'accueil d'origine, du même côté mais en cartes et sans symétrie : une grande colonne à gauche (École, puis Santé et Concentration), une étroite à droite (Journal, Objectifs, Projet perso). Colonnes de 34, 45 et 21 % sur grand écran.
  - **Tableau de bord** (`tableau`, `TableauDeBord.tsx`) : les 7 onglets en mosaïque ; la carte « Agenda et objectifs » porte la journée en ruban et les tâches à cocher, la carte Concentration le minuteur (`ChronoVue` en disposition `carte`). Son code n'est chargé que s'il est choisi (`TableauAuBesoin.tsx`).
- **Taille selon l'importance** : sur le tableau de bord, Agenda et objectifs, École, Pilote, Santé, Finances, Bilan, Concentration ; en cartes autour de la nébuleuse, École puis Objectifs (`PAGES_HAUT`). La place se partage selon deux termes voisins de Fibonacci (233 et 144, donc au nombre d'or), l'écart est de 13 px, les chiffres clés baissent avec le rang (`data-taille`). Une page cachée laisse sa place à sa voisine. Finances, Bilan, Pilote et l'agenda du tableau de bord arrivent après l'affichage : la carte montre d'abord le résumé de la page.
- **Contenu d'une carte** (`contenuOnglet`, `CarteOnglet.tsx`) : chiffre clé, précision, puis une liste (`Lignes`) sept barres (`Semaine`) ou une courbe (`courbe`) qui remplissent la place restante. Plusieurs vues défilent dans un `Carrousel` `compact`, dont les points sont un seul bouton dans le coin. Seules les lignes entières s'affichent, jamais une ligne coupée.
- **Accueil du téléphone** (« Jarvis » et « Nébuleuse et cartes ») : la nébuleuse seule sur un écran, puis les 6 mêmes cartes d'un glissé vers le bas ou par « Mes onglets », avec la transition de l'accueil en deux vues. Le tableau de bord, lui, s'empile et défile.
- **Barre du téléphone** : Jarvis, Concentration, Menu. « Menu » (`/menu`) montre toutes les autres pages en cartes de 144, 89 et 55 px de haut, larges au nombre d'or ; la note et le journal en premier. « Jarvis » revient toujours sur la nébuleuse.
- **Accueil en deux vues** (`DeuxVues.tsx`, quand Jarvis tient sur un écran : condition `hud`, et sur téléphone) : vue 1 l'accueil choisi, vue 2 les 8 pages sans carte en haut, en grandes cartes plein écran (`CartesPages.tsx`, `PAGES_BAS`) ; sur téléphone, les cartes des onglets. Un geste (molette, pavé tactile, glissé de 60 px, Page suivante / précédente) bascule d'un coup, sans entre-deux : la vue 2, fixée sous l'écran, monte en 0,75 s pendant que Jarvis recule (échelle 0,9, assombri, **sans flou**). 0,9 s de pause absorbe l'inertie du pavé tactile ; un défilement possible à l'intérieur (discussion, liste) passe avant la bascule, jugé au départ du geste au doigt. La vue cachée est `inert`. Sur un écran plus petit en paysage, la vue 2 suit Jarvis dans la page.
- **Grandes cartes de la vue 2** (`CartesPages.tsx`, `ApercuPage.tsx`) : titre, puis un aperçu poussé en bas (chiffre clé en chasse fixe, mini-courbe, barre ou courte liste) ; sans données, le résumé de la page. Le bouton retour du navigateur ramène à la vue 2 (`sessionStorage` `jarvis:vue-accueil`), le bouton « Menu » à la vue d'où la page a été ouverte (`jarvis:depart`), sinon à celle où elle a sa carte (`vueDe`).
- **Bouton « Menu »** (`RetourAujourdhui`) : ramène à l'accueil (sur téléphone, au menu en cartes si la page en vient). Le même sur toutes les pages : « ↑ Menu », sur toute la largeur du contenu, pour ne pas changer de place d'une page ou d'un appareil à l'autre. Nom accessible constant : « Retour au menu ». Les 3 dernières notifications non lues y défilent (`DernieresNotifications.tsx`) : une animation CSS, vitesse constante, bouton pour l'arrêter ; rien à dire, rien d'affiché.
- **Mouvement** : lent et rare (dérive de la brume, fondu des carrousels toutes les 5 s, transitions de page). Une page s'ouvre depuis la carte touchée et s'y referme (`Transitions.tsx` mesure la carte à l'écran ; carte absente : fondu). Tout s'arrête avec « moins d'animations ».
- **Thème** : deux réglages indépendants, choisis dans la page Personnalisation ou par Ctrl+K. Les **couleurs** : lavande (par défaut, reprise de Second Brain), ambre ou sauge, posées dans `data-theme`. Le **mode** : clair (par défaut), sombre ou automatique (comme l'appareil) (« Thème clair »…), résolu en `data-mode="clair|sombre"`. Chaque couleur a sa version claire, à l'accent assombri pour rester AA : cuivre `#8A5A32`, sauge `#3F6B4A`, lavande `#4F5BC4`. Les deux choix sont gardés dans le navigateur (`localStorage`) et appliqués avant l'affichage par un petit script dans `<head>` (`lib/theme.ts`), qui recale aussi la couleur de la barre d'état de l'iPhone.

## Écrans et toucher (décembre 2026)

Appareils de référence : iPhone 17 (402 × 874 points) et iPad Air 13" 2025 (1024 × 1366 en portrait).

| Mise en page de l'accueil | Condition | Disposition |
|---|---|---|
| Téléphone | moins de 640 px, **ou écran tactile en portrait** (iPad debout) | la nébuleuse sur un écran, puis les 6 cartes ; barre d'onglets en bas (moins de 768 px, ou tactile en portrait) |
| Tablette | de 640 px au HUD, en paysage ou à la souris | cercle et discussion côte à côte, domaines en 3 × 2 |
| HUD | au moins 80rem de large **et** 43rem de haut (variante `hud:`) | grille au nombre d'or, un seul écran |

Les paliers `sm:`, `md:`, `lg:` et `xl:` de Tailwind sont redéfinis en tête de `globals.css` : ils ne valent qu'en paysage ou avec une souris. Un iPad qu'on tourne en portrait passe donc tout seul en version téléphone, sur toutes les pages.

Règles :

- **Deux colonnes au nombre d'or** (1,618 : 1) : `lg:grid-cols-phi`, ou `lg:grid-cols-phi-inverse` quand la grande est à droite. L'essentiel de la page va dans la grande colonne, ce qu'on règle ou consulte moins dans la petite. C'est une convention pour garder les mêmes proportions partout, pas une loi de la beauté : quatre chiffres clés restent en colonnes égales, et les écarts suivent l'échelle de Tailwind. Un graphe de la grande colonne prend `grand` (`Barres.tsx`) pour garder ses légendes à la taille des autres.
- **Cibles de 44 × 44 px au doigt** (`pointer: coarse`). Une commande compacte prend la classe `compact`, qui ne la réduit qu'à la souris. Ne pas utiliser `!min-h-*` : l'`!important` de Tailwind empêche tout rattrapage au doigt. Une icône seule prend `pointer-coarse:size-11`.
- **Champs à 16 px au doigt**, sinon Safari iOS zoome à chaque saisie (règle `.champ` en fin de `globals.css`).
- **Survol réservé aux souris** : les `:hover` maison vont sous `@media (hover: hover)` (les `hover:` de Tailwind le font déjà). Rien d'important ne doit vivre seulement dans un `title`.
- **Zones sûres** : tout élément collé à un bord ajoute `var(--zone-haut|bas|gauche|droite)`.
- **Mode app** : `app/manifest.ts` et `appleWebApp` dans `layout.tsx` ; barre d'état en `default`, colorée par `themeColor`.
- **Garde-fou** : `e2e/ecrans.spec.ts` vérifie chaque page sur ordinateur, iPhone et iPad (débordement, 16 px, 44 px, chevauchements de l'accueil) et dépose des captures dans `test-results/ecrans/`. En local, la capture pleine page de Chromium perd l'émulation tactile : seule la capture du premier écran (`<page>.png`) est fidèle.
- **Accessibilité et Lighthouse** : `e2e/accessibilite.spec.ts` passe axe-core (règles automatiques des WCAG 2.2 A et AA) sur chaque page, en clair et en sombre ; `e2e/lighthouse.spec.ts` exige 90 en performance et 100 en accessibilité et bonnes pratiques sur l'accueil, le journal, les finances et l'agenda. axe ne couvre qu'une partie des WCAG : clavier, ordre de lecture et sens des textes se vérifient encore à la main.

## Bande du ScreenPad (décembre 2026)

`/ecran` (`EcranVue.tsx`), 1536 × 412 points avec le zoom de 125 % de GNOME. Demandes de Tim : reprendre l'outil de concentration, le thème lavande clair et le visuel de Jarvis.

- **Morceaux partagés** : la lecture des données, les actions et les colonnes sont dans `Journee.tsx`, repris par l'accueil « Tableau de bord ». `EcranVue.tsx` ne garde que la mise en page de la bande.
- **Même outil, couché** : `ChronoVue` en disposition « bande », jamais un second minuteur. L'orbe de l'accueil est au creux du cadran ; il ne respire que pendant une séance (12 images par seconde), pour ne pas user la batterie sur un écran toujours allumé.
- **La journée en ruban** : sessions pleines, rendez-vous cernés, passé en gris, moment en cours en accent. Pas d'heure affichée en plus (retirée à la demande de Tim).
- **Deux vues par colonne** (« Aujourd'hui | En retard », « Échéances | Semaine ») plutôt que cinq colonnes tronquées.
- **Couleurs à part** : toujours lavande, clair par défaut, sombre par la touche lune (dessinée comme une touche de clavier d'iPad). Ce choix ne touche pas le reste de Jarvis.

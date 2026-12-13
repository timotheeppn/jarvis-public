# La méthode des 3 documents

Jarvis n'est pas qu'un tableau de bord : il sert à **atteindre tes objectifs**. Ces objectifs, tu les écris dans trois documents. Ils décrivent ton projet perso : où tu vas, avec quoi, et comment tu avances chaque semaine. Jarvis les lit et s'en sert partout : la discussion, le résumé de la semaine, la revue du dimanche.

| Document | La question | Ce qu'il contient | Rythme |
|---|---|---|---|
| **1. La Boussole** | Où je vais ? | Un objectif unique à 2 ou 3 ans, les chemins pour y arriver (plan A, B, C), l'anti-vision (ce que tu refuses de devenir), tes limites rouges, la feuille de route par semestre et par axe, ton pitch de 30 secondes. | Relue tous les 6 mois |
| **2. L'Unfair Advantage** | Avec quoi ? | Tes atouts combinés (le *skill stack* : ce que peu de gens ont tous à la fois), ce qui reste à renforcer, et le **crash-test** : 5 questions à 5 à 7 proches, pour vérifier que les autres voient les mêmes forces que toi. | Après le crash-test |
| **3. Le PAO** (Plan d'Actions Opérationnel) | Comment, cette semaine ? | L'ordre des priorités, ton calendrier, la cadence (revue du dimanche), les pare-feux, les **4 modes P.A.C.E.** (Nominal, Plan B, Dégradé, Survie) avec leurs cibles, le suivi chiffré et les livrables datés. | Chaque dimanche |

La Boussole donne la direction, l'Unfair Advantage dit sur quoi s'appuyer, le PAO transforme les deux en semaines concrètes.

## Ce que Jarvis en fait

- **Discussion** (la nébuleuse) : Claude reçoit tes 3 documents. Il répond en gardant ton objectif en tête, rappelle tes limites rouges (le sommeil, par exemple) et relie ce que tu fais à ta feuille de route.
- **Résumé de la semaine** (page Bilan) : il juge ta semaine par rapport à ta Boussole et à ton PAO, pas dans l'absolu.
- **Revue du dimanche** : le mode P.A.C.E. de la semaine, ses cibles et tes 3 priorités, tels que ton PAO les définit.
- **Axes** : Jarvis range tout dans 4 axes (études, aviation, corps, perso) ; tes axes viennent de la feuille de route de ta Boussole.

## Où sont les documents

Ce sont des documents **personnels** : ils ne vont jamais dans le dépôt.

- Tes documents : `~/.local/share/jarvis/methode/` (ou le dossier `JARVIS_METHODE`), fichiers `1-boussole.md`, `2-unfair-advantage.md`, `3-pao.md`. Un fichier manquant est simplement ignoré.
- Les modèles vierges, à remplir : [`modeles/`](modeles/). L'onboarding (`/onboarding` dans Claude Code) t'aide à les écrire.
- Tu peux les garder ailleurs (Claude Docs, Obsidian…) : demande à Claude Code de recopier la dernière version dans ce dossier quand tu les modifies.

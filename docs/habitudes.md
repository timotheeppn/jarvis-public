# Tendances, habitudes et règles proposées

Jarvis compte, compare et propose. Aucun appel à Claude : les mêmes données donnent toujours la même réponse.

| Niveau | Ce que ça fait | Code |
|---|---|---|
| Règles | Heures, durées et délais au choix, avec une valeur par défaut | `src/cerveau/regles.py` (`REGLAGES`), table `regles_valeurs` |
| Statistiques | Semaines face aux cibles, moments de la journée où les sessions sont tenues | `src/services/tendances.py`, `habitudes.py` |
| Règles proposées | Une habitude nette devient une proposition, jamais appliquée sans accord | `habitudes.proposer`, table `regles_proposees` |

## Tendances

Chaque semaine est comparée aux cibles du mode P.A.C.E. (ou aux heures du plan de révisions). Sur les 4 dernières semaines entières où quelque chose est noté :

- **en baisse** ou **en hausse** : plus de 20 % d'écart, deux semaines de suite ;
- **sous la cible** : au moins 3 semaines ;
- **la correction** : une seule, celle de la cible la moins bien tenue la dernière semaine.

Les **séances de révision ratées** des 7 derniers jours y sont résumées en une phrase (faites, prévues, UV les plus manquées). Elles ne comptent ni dans « à rendre » ni dans « En retard », réservés aux devoirs, aux examens et aux priorités 1 (`IMPORTANTE`, `src/repositories/objectifs.py`).

## Habitudes

Une session du plan est **tenue** si sa tâche est cochée le jour même, ou si le chrono a tourné pendant la session (à 30 min près). Les jours où rien n'est noté ne comptent pas. Il faut 8 sessions sur 28 jours pour conclure sur un moment (matin, après-midi, soir).

- Le planificateur remplit d'abord les moments les mieux tenus, dès que deux moments sont connus.
- **Matin** ou **soir** tenu moins de 3 fois sur 10, et bien moins que le reste : Jarvis propose de ne plus rien y placer (`debut_plan` à 12:00, `fin_plan` à 19:00).
- **Chronos courts** : si la moitié durent bien moins que la session maximale, il propose des sessions plus courtes (`session_max`).

Les propositions se calculent chaque matin à 6 h, une fois chacune.

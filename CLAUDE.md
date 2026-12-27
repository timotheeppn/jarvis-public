# CLAUDE.md — consignes pour modifier Jarvis

Jarvis est le tableau de bord personnel d'une seule personne (Tim), en français, utilisé sur PC Linux, iPhone et iPad. Il est modifié surtout par une IA : garde le code simple, local et explicite.

D'autres personnes l'installent pour elles depuis GitHub : si la personne avec qui tu parles n'est pas Tim, ou découvre le dépôt, suis la compétence `onboarding` (`.claude/skills/onboarding/SKILL.md`, résumé dans `BIENVENUE.md`). Son prénom, son profil et ses pages cachées sont dans `JARVIS_PRENOM`, `JARVIS_PROFIL`, `JARVIS_PAGES_MASQUEES` (`src/core/profil.py`).

Jarvis sert à atteindre les objectifs décrits dans les **3 documents de la méthode** (Boussole, Unfair Advantage, PAO : `docs/methode/README.md`). Ils sont personnels, hors du dépôt (`~/.local/share/jarvis/methode/`, `src/core/methode.py`), et Claude les reçoit dans la discussion et le résumé de la semaine. Une fonction nouvelle doit servir ces objectifs.

## Carte

- `web/` : interface Next.js (App Router, React, Tailwind). Une page = `web/app/<page>/page.tsx` + une vue `web/components/<Page>Vue.tsx`. Types partagés : `web/lib/types.ts`. Appels serveur : `web/lib/api.ts` ; côté navigateur : `web/lib/client.ts` qui passe par le relais `web/app/api/jarvis/[...chemin]`.
- `src/api/` : FastAPI. `jarvis.py` (`/api/v1/*`, conventions en tête, assemble `routes/<domaine>.py` ; horloge et aides : `routes/commun.py`), `cerveau.py` (`/api/v1/cerveau/*`), `main.py` (jeton, tâches de fond).
- `src/services/` : règles métier par domaine. `src/repositories/` : SQL pur, un fichier par domaine.
- `src/cerveau/` : tout appel à Claude (`ia.py` lance `claude -p` avec un schéma JSON). `discussion.py` exécute les actions du chat (rdv, tâche, projet financier, suivis libres, routines, méthodes, demandes d'évolution, replanifier) et écrit l'historique Markdown dans Obsidian. `automate.py` lance les routines et relit les discussions le soir.
- `src/jarvis/compagnon.py` : réponses sans IA (navigation, relances).
- `db/schema.sql` (structure), `db/donnees_initiales.sql`, `db/migrations/NNN_*.sql`. Détails : `docs/architecture.md`.

## Commandes

```bash
scripts/verifier.sh                                  # tout ce que fait la CI (hook pre-push : git config core.hooksPath .githooks)
env/bin/python -m pytest -q                          # tests Python (base temporaire, JARVIS_IA=0)
env/bin/ruff check src scripts main.py tests && env/bin/ruff format src scripts main.py tests
env/bin/vulture src main.py --min-confidence 80      # code mort (bloquant en CI)
cd web && npm run typecheck && npm run test:unit
cd web && PYTHON=env/bin/python npx playwright test --trace off   # e2e, 4 couloirs en parallèle (E2E_COULOIRS=1 pour un seul)
scripts/dev.sh                                       # Jarvis de dev : http://localhost:8530 (iPhone : https://<pc>.ts.net:8444)
scripts/dev.sh copie                                 # rafraîchit la base de dev depuis la vraie
```

## Trois Jarvis qui ne se touchent pas

| | Dossier | Ports | Base |
|---|---|---|---|
| **Vrai Jarvis** (celui de Tim, iPhone compris) | `~/Jarvis`, toujours sur `origin/main` | 8520 / 8521 | `~/.local/share/jarvis/jarvis.db` |
| **Dev** (`scripts/dev.sh`, badge DEV) | ce dépôt, branche en cours | 8530 / 8531 | `data/dev/jarvis.db`, copie de la vraie |
| **Tests e2e** | ce dépôt | 8540 à 8547 (2 par couloir, `web/e2e/couloirs.ts`) | `data/e2e/<couloir>/`, jetable |

- On développe et on teste **uniquement** dans ce dépôt. Ne jamais modifier `~/Jarvis` ni la vraie base.
- Le vrai Jarvis se met à jour **après fusion dans main** : `scripts/mettre-a-jour.sh` (sauvegarde, migrations, relance). Ne le lancer que si Tim l'a demandé ou autorisé.
- `scripts/jarvis-launch.sh` lancé d'ici agit toujours sur le vrai Jarvis (`~/Jarvis`).

Projets Playwright : `ordinateur`, `iphone`, `ipad-portrait`, `ipad-paysage`. Sur ce PC, Chromium = Brave : `PW_CHROMIUM_PATH=/opt/brave.com/brave/brave-browser`.

## Règles

- **Couches** : route (validation pydantic, pas de SQL) → service (règles, `db_session()`) → repository (`conn` en premier argument, jamais de `commit`). Les calculs purs à part, testés sans base.
- **Schéma** : toute modification de table = nouvelle migration `db/migrations/NNN_nom.sql` (numéro suivant) **et** même changement dans `db/schema.sql`. `tests/test_migrations.py` compare base migrée et base neuve. Ne jamais modifier une migration publiée.
- **Vraie base** (`~/.local/share/jarvis/jarvis.db`) : jamais dans un test ni en dev. Une migration s'essaie sur la base de dev (`scripts/dev.sh copie` puis `scripts/dev.sh`), et n'atteint la vraie base que par `scripts/mettre-a-jour.sh` après fusion.
- **Réglages** : `src.config.get_secret(section, clé)` lit `SECTION_CLE` dans l'environnement puis `~/.config/jarvis/secrets.env`. Aucun secret ni donnée personnelle dans le dépôt, les tests ou les commits.
- **IA** : passer par `src/cerveau/ia.py` ; toujours un repli sans IA ; les tests ne lancent jamais Claude.
- **Interface** : mobile d'abord (cibles 44 px, champs 16 px, zones sûres), thèmes clair et sombre, jetons de `web/app/globals.css` (`docs/design.md`). Toute page doit passer `web/e2e/ecrans.spec.ts`, `accessibilite.spec.ts` (axe, WCAG 2.2 AA) et garder ses notes Lighthouse (`lighthouse.spec.ts`).
- **Langue** : noms du domaine, textes, commentaires et commits en français. Commits `type(portée): message` (feat, fix, refactor, docs, test, chore, ci).
- **Simplicité** : pas de nouvelle dépendance sans nécessité ; supprimer le code mort plutôt que le garder « au cas où » ; mettre à jour `CHANGELOG.md` (« Non publié ») et la doc quand le comportement visible change.
- **Tests e2e** : importer `test` de `web/e2e/outils.ts`, jamais d'adresse ni de port en dur (`baseURL`) ; un fichier ne compte pas sur ce qu'un autre a laissé dans la base. Pendant le travail, lancer les fichiers concernés (`npx playwright test journal`) ; la CI passe la série complète.
- **Flux** : une branche par sujet, PR vers `main`, fusion *squash* quand la CI (`ci.yml`, et `web.yml` sauf doc seule) est verte. Si la CI ne tourne pas, `scripts/verifier.sh` vert (dit dans la PR) la remplace.

## Héritage

Jarvis vient d'un fork de DynaStasis (licence MIT, voir `NOTICE`) : le crédit reste dans `README.md`, `LICENSE` et `NOTICE`. Les tables `semaines_audit`, `score_config`, `modes_config`, `logos_gpa` ne sont plus lues ; elles restent parce qu'elles contiennent des lignes.

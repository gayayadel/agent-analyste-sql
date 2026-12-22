# Agent IA analyste SQL : un LLM local qui interroge les prix des carburants

[![CI](https://github.com/gayayadel/agent-analyste-sql/actions/workflows/ci.yml/badge.svg)](https://github.com/gayayadel/agent-analyste-sql/actions/workflows/ci.yml)

Un **agent LLM** qui répond en français à des questions comme *« Où faire le plein de diesel
le moins cher à Nantes en ce moment ? »*. Pour cela, il lit une couche de contexte, écrit du
SQL, l'exécute, se corrige en cas d'erreur et répond avec des chiffres sourcés. Il travaille
sur les données de mon projet [pipeline-prix-carburants](https://github.com/gayayadel/pipeline-prix-carburants)
(15 106 stations, 2024 → 2026).

**100 % gratuit et local** : le modèle (Qwen 2.5 7B) tourne sur un PC portable avec
[Ollama](https://ollama.com), sans clé d'API, et aucune donnée ne quitte la machine.

```
question ──► agent (LLM local) ──┬─► lire_contexte("glossaire.md")   « diesel » = 'Gazole'
                 ▲               ├─► lire_contexte("tables/...md")    grain, colonnes, pièges
                 │ observations  ├─► executer_sql("SELECT ...")      garde-fous, lecture seule
                 └───────────────┤      └─ erreur ? renvoyée au modèle, qui corrige
                                 └─► repondre(réponse, requête)
```

## Ce que le projet montre

- **Boucle d'agent avec appel d'outils** (*tool calling*), écrite à la main pour en
  maîtriser chaque étape : nombre d'étapes borné, erreurs d'outil renvoyées comme
  observations, trace complète de chaque appel.
- **Couche de contexte en Markdown** (`contexte/`), lue par l'agent à la demande, comme le
  ferait un analyste qui découvre une base :
  - `index.md` : point d'entrée, toujours dans le prompt (périmètre, fichiers, tables, méthode) ;
  - `glossaire.md` : les mots des utilisateurs traduits en SQL (*diesel* → `'Gazole'`,
    *en ce moment* → `2026-12-16`, *Paris* → `code_departement = '75'`...) ;
  - `regles.md` : conventions et pièges connus (pourcentages déjà ×100, casse des villes...) ;
  - `exemples.md` : questions résolues avec leur requête validée ;
  - `tables/<table>.md` : une fiche par table (grain, colonnes, unités, pièges, requêtes types).
- **Contexte testé comme du code** : la CI exécute chaque requête SQL du contexte et vérifie
  que chaque colonne documentée existe vraiment. Une documentation fausse casse le build.
- **Garde-fous** : le SQL d'un LLM est traité comme une entrée non fiable. Il est analysé par
  `sqlglot` (une seule instruction, lecture seule) et exécuté dans une base en mémoire où
  l'accès aux fichiers est coupé et la configuration verrouillée. Les résultats sont plafonnés
  et chaque requête a un délai maximal.
- **Évaluation chiffrée** : 30 questions de référence notées automatiquement, et une comparaison
  avec une version sans agent (une seule génération de SQL) pour mesurer ce qu'apporte la boucle.

## Résultats

Évaluation sur **30 questions** de référence, plus **10 questions de contrôle** jamais
utilisées pendant la mise au point. Modèle `qwen2.5:7b` en local, température 0.

| Système | 30 questions | 10 questions de contrôle | Temps moyen |
|---|---|---|---|
| **Agent final (v5)** | **26/30 (87 %)** | **10/10** | 31 s |
| Sans agent : une seule génération de SQL, toutes les fiches dans le prompt | 19/30 (63 %) | 7/10 | 6 s |

![précision par catégorie](reports/precision_par_categorie.png)

L'agent fait la différence là où il faut **comprendre la question** plutôt qu'écrire du SQL :
synonymes (*diesel*, *superéthanol*, *GPL*), expressions de temps (*aujourd'hui*, *l'été dernier*),
et surtout **questions hors périmètre** : sans agent, le modèle invente toujours une requête ;
l'agent répond que la base ne contient pas l'information (enseignes, volumes, cours du pétrole).

### Une démarche itérative, guidée par les traces

Chaque version corrige un défaut observé dans les traces de la précédente :

| Version | Ce qui change | Série complète |
|---|---|---|
| v1 | boucle simple | interrompue : le modèle a généré 9 000 tokens sans s'arrêter → plafond de tokens par appel |
| v2 | relance quand le modèle annonce une action sans la faire, erreurs SQL enrichies des vraies colonnes | abandonnée : **régression** (6/12 contre 11/12), le modèle écrivait « repondre » en texte |
| v3 | relance seulement avant la première requête réussie, finalisation sans outils, requêtes en échec répétées bloquées, SQL écrit en texte exécuté | 21/30 |
| v4 | **sélection automatique du contexte** : glossaire, fiches des tables et exemples les plus proches injectés avant le premier appel | 23/30 |
| v5 | glossaire des notions absentes de la base, jours de la semaine écrits en toutes lettres | **26/30** |

Le plus gros gain vient de la couche de contexte (v4, v5), pas du code de la boucle.
Comme v2 à v5 ont été réglées en regardant les 30 questions, le score principal peut être
optimiste. Le jeu de contrôle sert à vérifier que les gains se généralisent : il a été
lancé une seule fois, sur la version finale.

### Anti-hallucination

Une **vérification d'ancrage** contrôle que chaque chiffre de la réponse figure dans le
résultat d'une requête exécutée. Lors d'un essai de la v3, elle a révélé que le modèle avait inventé un prix
(0,965 €/L) lors de la finalisation. Depuis, la finalisation n'est autorisée qu'après une
requête réussie. En v5 : 1 réponse sur 30 contient un chiffre non sourcé (une somme calculée
de tête), 0 sur les 10 questions de contrôle.

### Limites observées

Les 4 échecs restants viennent du modèle 7B, pas des données : il ajoute un filtre de date
sur une table qui n'en a pas (Paris, Corse), oublie de filtrer sur la ville (Nantes) ou
additionne de tête au lieu d'écrire `sum()`. Un modèle plus gros (`qwen2.5:14b`) ou un modèle
d'API corrigerait probablement une partie de ces erreurs. La notation est automatique : la
référence sans agent est jugée sur le tableau de résultats brut, ce qui l'avantage plutôt.

Détail, question par question : [`reports/resultats.md`](reports/resultats.md) et les
traces complètes dans `evals/resultats/`.

## Démarrage

```bash
# 1. Ollama (https://ollama.com) puis le modèle (~5 Go)
ollama pull qwen2.5:7b

# 2. Le projet
pip install -e ".[dev]"
agent-sql "Quel département était le moins cher pour le gazole en septembre 2026 ?"

# 3. Évaluation et rapport
python -m agent_sql.evaluation --system agent
python -m agent_sql.evaluation --system baseline
python -m agent_sql.report
pytest -q        # tests sans LLM
```

Sur un PC avec GPU intégré Intel Arc, lancer Ollama avec `OLLAMA_VULKAN=1` et
`OLLAMA_IGPU_ENABLE=1` divise le temps de réponse par trois environ (le prompt, long à cause
du contexte, est traité sur le GPU).

Les données (`data/*.parquet`, 7 Mo) sont extraites de l'entrepôt du projet carburants par
`scripts/build_dataset.py`.

## Structure

```
contexte/            couche de contexte lue par l'agent (index, glossaire, règles, exemples, tables/)
src/agent_sql/
  agent.py           boucle de l'agent, outils, client Ollama, référence sans agent
  catalog.py         lecture du contexte (chemins limités au dossier) et recherche dans le glossaire
  database.py        DuckDB en mémoire, garde-fous SQL
  evaluation.py      notation automatique des réponses
  report.py          synthèse des évaluations
  cli.py             commande `agent-sql`
evals/               questions de référence et résultats bruts (traces JSONL)
data/                données Parquet
tests/               tests sans LLM (faux modèle scripté)
```

## Limites

- Un modèle de 7 milliards de paramètres sur CPU/GPU intégré : 15 à 60 s par question.
- La notation automatique vérifie que les bonnes valeurs figurent dans la réponse ; elle
  ne juge pas la qualité de la rédaction.
- 30 questions, c'est assez pour comparer deux approches, pas pour une mesure fine : une
  question vaut 3,3 points.

## Licence

MIT. Données : [Prix des carburants en France](https://www.prix-carburants.gouv.fr/rubrique/opendata/), ministère de l'Économie, Licence Ouverte 2.0.

# Résultats de l'évaluation

30 questions en français notées automatiquement (`evals/questions.json`, `src/agent_sql/evaluation.py`). Modèle local `qwen2.5:7b`, température 0.

## Système final contre référence sans agent

| Système | Bonnes réponses | Réponses avec chiffre non sourcé | Temps moyen | Appels d'outils (moy.) |
|---|---|---|---|---|
| Agent v5 : + glossaire des notions absentes, jours de la semaine explicites | **26/30 (87%)** | 1 | 31 s | 1.2 |
| Sans agent : une seule génération de SQL | **19/30 (63%)** | — | 6 s | 0.1 |

## Itérations de l'agent

Chaque version corrige un défaut observé dans les traces de la précédente. v1 et v2 ont été arrêtées en cours de série (v2 a été abandonnée car elle régressait).

| Version | Questions q01-q12 | Série complète (30) |
|---|---|---|
| Agent v1 : boucle simple | 11/12 | interrompue |
| Agent v2 : + relance si le modèle annonce sans agir, erreurs enrichies | 6/12 | interrompue |
| Agent v3 : + finalisation, requêtes répétées bloquées, SQL écrit en texte exécuté | 10/12 | 21/30 (70%) |
| Agent v4 : + sélection automatique du contexte (glossaire, fiches, exemples) | 11/12 | 23/30 (77%) |
| Agent v5 : + glossaire des notions absentes, jours de la semaine explicites | 11/12 | 26/30 (87%) |

## Par catégorie

| Catégorie | Agent v5 | Sans agent |
|---|---|---|
| autoroute | 100% | 67% |
| dispersion | 100% | 100% |
| geographie | 60% | 100% |
| hors_perimetre | 100% | 0% |
| ruptures | 100% | 50% |
| rythme | 50% | 0% |
| services | 100% | 100% |
| simple | 100% | 100% |
| station | 67% | 100% |
| synonyme | 100% | 33% |
| temps | 100% | 50% |

## Jeu de contrôle (10 questions jamais utilisées pour régler l'agent)

Les versions v2 à v5 ont été corrigées en regardant les échecs sur les 30 questions principales, ce qui peut surestimer leur score. Ce second jeu, écrit avant d'être lancé une seule fois, mesure ce qui se généralise.

| Système | Bonnes réponses | Réponses avec chiffre non sourcé |
|---|---|---|
| Agent v5 : + glossaire des notions absentes, jours de la semaine explicites | **10/10 (100%)** | 0 |
| Sans agent : une seule génération de SQL | **7/10 (70%)** | — |

## Échecs du système final

| Question | Verdict | Réponse (début) |
|---|---|---|
| q12 — Combien y a-t-il de stations à Paris ? | valeurs attendues absentes : [146] | Je n'ai pas pu obtenir de résultat fiable pour répondre à cette question. |
| q15 — Combien de stations y a-t-il en Corse ? | valeurs attendues absentes : [161] | Je vais utiliser la fiche de la table `stations` pour comprendre comment filtrer par département.  -lire_contexte("tables/stations.md") |
| q16 — Quel est le prix du gazole le moins cher à Nantes en ce moment ? | valeurs attendues absentes : [1.829] | Le prix du gazole le moins cher en ce moment dans la région de Nantes est de 1.939 €/L pour le dernier jour disponible dans la base de donné |
| q25 — Le dimanche, y a-t-il plus de hausses ou de baisses de prix ? Donne les deux nombres. | valeurs attendues absentes : [94235, 64721] | Le dimanche, il y a plus de baisses de prix que de hausses. En effet, le nombre de baisses est de 40 226, tandis que le nombre de hausses es |

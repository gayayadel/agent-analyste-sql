# rythme_changements

**Grain** : une ligne par jour de la semaine et par heure (168 lignes), cumul sur toute la période.
**Usage** : à quel moment les stations changent leurs prix.
**Mots-clés** : jour de la semaine, dimanche, lundi, mardi, mercredi, jeudi, vendredi, samedi, heure, changements de prix, hausses, baisses, quand les prix changent.

| Colonne | Type | Description |
|---|---|---|
| `jour_semaine` | BIGINT | **0 = dimanche**, 1 = lundi, 2 = mardi, 3 = mercredi, 4 = jeudi, 5 = vendredi, 6 = samedi |
| `heure` | BIGINT | 0 à 23 (heure locale) |
| `nb_changements` | BIGINT | changements de prix |
| `nb_hausses` | BIGINT | dont hausses |
| `nb_baisses` | BIGINT | dont baisses |

**Pièges** : tous carburants confondus, pas de colonne `carburant`.

## Requêtes types

Jour de la semaine avec le plus de hausses :

```sql
SELECT jour_semaine, sum(nb_hausses) AS hausses
FROM rythme_changements
GROUP BY jour_semaine ORDER BY hausses DESC LIMIT 1
```

Les trois heures où les prix changent le plus :

```sql
SELECT heure, sum(nb_changements) AS changements
FROM rythme_changements
GROUP BY heure ORDER BY changements DESC LIMIT 3
```

# prix_departement_mois

**Grain** : une ligne par mois, département et carburant (20 553 lignes, de 2024-01 à 2026-12).
**Usage** : comparer des départements ou des régions, classer les départements.
**Mots-clés** : département, départements, région, régions, le département le moins cher, le plus cher, classement, comparaison entre départements, mois.

| Colonne | Type | Description |
|---|---|---|
| `mois` | DATE | premier jour du mois |
| `code_departement` | VARCHAR | `'01'` ... `'95'`, `'2A'`, `'2B'` |
| `nom_departement` | VARCHAR | nom du département |
| `nom_region` | VARCHAR | nom de la région |
| `carburant` | VARCHAR | carburant |
| `nb_stations` | BIGINT | stations ayant un prix ce mois-là |
| `prix_median` | DOUBLE | prix médian du département, €/L |

**Pièges** : pour une région, la moyenne des médianes départementales est une approximation
(à signaler dans la réponse). Décembre 2026 est incomplet. Vérifier `nb_stations` pour l'E85
et le GPLc.

## Requêtes types

Les 5 départements les moins chers pour le gazole en novembre 2026 :

```sql
SELECT code_departement, nom_departement, round(prix_median, 3) AS prix, nb_stations
FROM prix_departement_mois
WHERE carburant = 'Gazole' AND mois = DATE '2026-11-01'
ORDER BY prix_median LIMIT 5
```

Approximation par région (moyenne des médianes départementales, pondérée par le nombre de stations) :

```sql
SELECT nom_region, round(sum(prix_median * nb_stations) / sum(nb_stations), 3) AS prix
FROM prix_departement_mois
WHERE carburant = 'E10' AND mois = DATE '2026-11-01'
GROUP BY nom_region ORDER BY prix
```

# prix_national_jour

**Grain** : une ligne par jour et par carburant (6 486 lignes, du 2024-01-01 au 2026-12-16).
**Usage** : prix national d'un jour, évolution dans le temps, records, comparaison entre carburants.
**Mots-clés** : prix national, prix en France, prix médian, prix d'un jour, aujourd'hui, en ce moment, évolution, variation, hausse, baisse, record, plus haut, plus bas, plus cher, moins cher, médiane, moyenne, centile, écart, dispersion, été, année, litre, combien coûte.

| Colonne | Type | Description |
|---|---|---|
| `jour` | DATE | jour |
| `carburant` | VARCHAR | `Gazole`, `E10`, `SP95`, `SP98`, `E85`, `GPLc` |
| `nb_stations` | BIGINT | stations ayant un prix ce jour-là pour ce carburant |
| `prix_median` | DOUBLE | prix médian, €/L |
| `prix_moyen` | DOUBLE | prix moyen, €/L |
| `prix_p10` | DOUBLE | 10e centile, €/L |
| `prix_p90` | DOUBLE | 90e centile, €/L |

**Pièges** : c'est la table de référence pour un prix national ; ne pas le recalculer à partir
des départements ou des stations.

## Requêtes types

Prix médian du gazole le dernier jour :

```sql
SELECT jour, round(prix_median, 3) AS prix
FROM prix_national_jour
WHERE carburant = 'Gazole' AND jour = DATE '2026-12-16'
```

Jour le plus cher de 2025 pour le SP98 :

```sql
SELECT arg_max(jour, prix_median) AS jour, round(max(prix_median), 3) AS prix
FROM prix_national_jour
WHERE carburant = 'SP98' AND year(jour) = 2025
```

Moyenne annuelle du prix médian par carburant :

```sql
SELECT year(jour) AS annee, carburant, round(avg(prix_median), 3) AS prix
FROM prix_national_jour
GROUP BY ALL ORDER BY carburant, annee
```

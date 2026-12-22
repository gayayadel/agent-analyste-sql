# ruptures_jour

**Grain** : une ligne par jour et par carburant (6 486 lignes).
**Usage** : pénuries, ruptures de stock, comparaison des carburants.
**Mots-clés** : rupture, ruptures, pénurie, pénuries, à sec, stock, manque de carburant, part des stations en rupture.

| Colonne | Type | Description |
|---|---|---|
| `jour` | DATE | jour (mesure à midi) |
| `carburant` | VARCHAR | carburant |
| `nb_stations` | BIGINT | stations qui distribuent ce carburant ce jour-là |
| `nb_stations_en_rupture` | BIGINT | stations en rupture à midi |
| `pct_en_rupture` | DOUBLE | part des stations en rupture, **en % déjà multiplié par 100** |

**Pièges** : une rupture déclarée depuis plus de 60 jours est considérée comme un arrêt de
vente, pas une pénurie : elle n'est pas comptée.

## Requêtes types

Pic de ruptures pour chaque carburant :

```sql
SELECT carburant, arg_max(jour, pct_en_rupture) AS jour, max(pct_en_rupture) AS pct_max
FROM ruptures_jour
GROUP BY carburant ORDER BY pct_max DESC
```

Taux de rupture moyen par mois en 2026 pour le gazole :

```sql
SELECT date_trunc('month', jour) AS mois, round(avg(pct_en_rupture), 2) AS pct
FROM ruptures_jour
WHERE carburant = 'Gazole' AND year(jour) = 2026
GROUP BY ALL ORDER BY mois
```

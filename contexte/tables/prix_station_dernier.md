# prix_station_dernier

**Grain** : une ligne par station et par carburant (39 266 lignes) : le dernier prix connu.
**Usage** : prix actuels, station la moins chère d'une ville ou d'un département.
**Mots-clés** : station la moins chère, où faire le plein, ville, commune, prix actuel dans une station, stations qui vendent.

| Colonne | Type | Description |
|---|---|---|
| `station_id` | BIGINT | identifiant, jointure avec `stations` |
| `carburant` | VARCHAR | carburant |
| `prix_litre` | DOUBLE | dernier prix publié, €/L |
| `jour` | DATE | date de ce dernier prix |

**Pièges** : environ 5 600 lignes ont un dernier prix antérieur au 2026-12-09 (stations fermées
ou qui ne publient plus). Pour parler de prix **actuels**, filtre `jour >= DATE '2026-12-09'`.

## Requêtes types

Les 3 stations les moins chères de Lyon pour le gazole, prix actuels :

```sql
SELECT s.adresse, s.ville, p.prix_litre, p.jour
FROM prix_station_dernier p JOIN stations s USING (station_id)
WHERE p.carburant = 'Gazole' AND s.ville ILIKE 'lyon%' AND p.jour >= DATE '2026-12-09'
ORDER BY p.prix_litre LIMIT 3
```

Nombre de stations qui vendent de l'E85 aujourd'hui, par région :

```sql
SELECT s.nom_region, count(*) AS stations
FROM prix_station_dernier p JOIN stations s USING (station_id)
WHERE p.carburant = 'E85' AND p.jour >= DATE '2026-12-09'
GROUP BY s.nom_region ORDER BY stations DESC
```

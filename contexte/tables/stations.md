# stations

**Grain** : une ligne par station (15 106 stations).
**Usage** : localiser les stations, filtrer par ville, département, région, autoroute, services.
**Mots-clés** : nombre de stations, combien de stations, stations-service, ville, département, région, autoroute, stations d'autoroute, automate, 24 h/24, services, adresse.

| Colonne | Type | Description |
|---|---|---|
| `station_id` | BIGINT | identifiant (clé de jointure) |
| `ville` | VARCHAR | commune, **casse variable** (`PARIS`, `Paris`, `PARIS 13`...) |
| `code_postal` | VARCHAR | code postal, 5 caractères |
| `adresse` | VARCHAR | adresse postale |
| `code_departement` | VARCHAR | `'01'`, `'2A'`, `'75'`... |
| `nom_departement` | VARCHAR | nom du département |
| `nom_region` | VARCHAR | région |
| `type_route` | VARCHAR | `'route'` (14 198) ou `'autoroute'` (908) |
| `automate_24_24` | BOOLEAN | automate de paiement 24 h/24 |
| `nb_services` | BIGINT | nombre de services proposés |
| `latitude`, `longitude` | DOUBLE | coordonnées WGS84 |

**Pièges** : pour Paris, utiliser `code_departement = '75'`. Une station n'a pas de région
renseignée.

## Requêtes types

Nombre de stations d'autoroute par région :

```sql
SELECT nom_region, count(*) AS stations
FROM stations WHERE type_route = 'autoroute'
GROUP BY nom_region ORDER BY stations DESC
```

Part des stations avec automate 24 h/24 à Paris :

```sql
SELECT round(avg(automate_24_24::INT) * 100, 1) AS pct
FROM stations WHERE code_departement = '75'
```

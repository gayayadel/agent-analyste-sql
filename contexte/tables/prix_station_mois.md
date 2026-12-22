# prix_station_mois

**Grain** : une ligne par station, carburant et mois (environ 1,2 million de lignes).
**Usage** : historique d'une station, d'une ville ou d'une commune ; comparaisons locales.
**Mots-clés** : historique d'une station, prix dans une ville sur un mois, prix moyen d'une ville, commune.

| Colonne | Type | Description |
|---|---|---|
| `station_id` | BIGINT | identifiant, jointure avec `stations` |
| `carburant` | VARCHAR | carburant |
| `mois` | DATE | premier jour du mois |
| `prix_moyen` | DOUBLE | prix moyen de la station sur le mois, €/L |

**Pièges** : table volumineuse ; filtre toujours sur `carburant` et une période. Pour un
niveau national ou départemental, préfère les tables agrégées.

## Requêtes types

Prix moyen du gazole à Toulouse, mois par mois en 2026 :

```sql
SELECT p.mois, round(avg(p.prix_moyen), 3) AS prix, count(*) AS stations
FROM prix_station_mois p JOIN stations s USING (station_id)
WHERE p.carburant = 'Gazole' AND s.ville ILIKE 'toulouse%' AND year(p.mois) = 2026
GROUP BY p.mois ORDER BY p.mois
```

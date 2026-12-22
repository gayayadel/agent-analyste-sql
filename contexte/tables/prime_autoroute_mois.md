# prime_autoroute_mois

**Grain** : une ligne par mois et par carburant (216 lignes, de 2024-01 à 2026-12).
**Usage** : combien coûte le plein sur autoroute par rapport au reste du réseau.
**Mots-clés** : autoroute, surcoût, supplément, plus cher sur autoroute, aire d'autoroute, prime, combien de plus, plein sur autoroute.

| Colonne | Type | Description |
|---|---|---|
| `mois` | DATE | premier jour du mois |
| `carburant` | VARCHAR | carburant |
| `prix_route` | DOUBLE | prix médian hors autoroute, €/L |
| `prix_autoroute` | DOUBLE | prix médian sur autoroute, €/L |
| `surcout_litre` | DOUBLE | `prix_autoroute - prix_route`, €/L |
| `surcout_pct` | DOUBLE | surcoût en %, **déjà multiplié par 100** |

## Requêtes types

Surcoût moyen sur autoroute en 2025, par carburant :

```sql
SELECT carburant, round(avg(surcout_litre), 3) AS surcout_eur_litre,
       round(avg(surcout_pct), 1) AS surcout_pct
FROM prime_autoroute_mois
WHERE year(mois) = 2025
GROUP BY carburant ORDER BY surcout_pct DESC
```

Surcoût d'un plein de 50 litres de gazole sur autoroute, dernier mois complet :

```sql
SELECT round(surcout_litre * 50, 2) AS surcout_plein_eur
FROM prime_autoroute_mois
WHERE carburant = 'Gazole' AND mois = DATE '2026-11-01'
```

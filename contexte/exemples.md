# Exemples de questions résolues

Chaque requête ci-dessous a été exécutée et validée. Adapte l'exemple le plus proche
plutôt que de repartir de zéro.

## « Combien coûte le diesel en ce moment ? »

Glossaire : *diesel* = `Gazole` ; *en ce moment* = dernier jour, 2026-12-16.

```sql
SELECT round(prix_median, 3) AS prix_median
FROM prix_national_jour
WHERE carburant = 'Gazole' AND jour = DATE '2026-12-16'
```

## « Le SP98 a-t-il augmenté entre janvier et juin 2026 ? »

```sql
SELECT round(max(prix_median) FILTER (WHERE jour = DATE '2026-06-30')
           - max(prix_median) FILTER (WHERE jour = DATE '2026-01-01'), 3) AS variation_eur
FROM prix_national_jour
WHERE carburant = 'SP98'
```

## « Quel est le département le plus cher pour l'E10 en octobre 2026 ? »

```sql
SELECT nom_departement, round(prix_median, 3) AS prix
FROM prix_departement_mois
WHERE carburant = 'E10' AND mois = DATE '2026-10-01'
ORDER BY prix_median DESC LIMIT 1
```

## « Où faire le plein de GPL le moins cher à Marseille ? »

Glossaire : *GPL* = `GPLc` ; prix actuels = `jour >= DATE '2026-12-09'`.

```sql
SELECT s.adresse, s.ville, p.prix_litre
FROM prix_station_dernier p JOIN stations s USING (station_id)
WHERE p.carburant = 'GPLc' AND s.ville ILIKE 'marseille%' AND p.jour >= DATE '2026-12-09'
ORDER BY p.prix_litre LIMIT 3
```

## « Combien de stations d'autoroute y a-t-il en France ? »

```sql
SELECT count(*) AS stations FROM stations WHERE type_route = 'autoroute'
```

## « L'écart de prix entre stations s'est-il creusé en 2026 pour le gazole ? »

Glossaire : *écart* = `prix_p90 - prix_p10`.

```sql
SELECT year(jour) AS annee, round(avg(prix_p90 - prix_p10), 3) AS ecart_moyen
FROM prix_national_jour
WHERE carburant = 'Gazole' AND year(jour) IN (2025, 2026)
GROUP BY annee ORDER BY annee
```

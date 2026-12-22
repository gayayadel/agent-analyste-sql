# Règles et pièges connus

## Règles SQL

- Dialecte **DuckDB**. Une seule requête `SELECT` (ou `WITH ... SELECT`) par appel.
- Les dates s'écrivent `DATE '2025-03-01'`. Extraction : `year(jour)`, `month(jour)`,
  `date_trunc('month', jour)`.
- Arrondis les prix à 3 décimales : `round(prix_median, 3)`.
- Pour « la ligne qui a le max » : `arg_max(colonne_voulue, colonne_a_maximiser)` ou
  `ORDER BY ... LIMIT 1`.
- Le résultat est tronqué à 200 lignes : agrège ou ajoute `LIMIT` plutôt que de tout lister.

## Pièges

1. **Ne jamais mélanger les carburants** dans une moyenne : filtre ou groupe par `carburant`.
2. **Moyenne de médianes ≠ médiane.** Pour un prix national, prends `prix_national_jour`
   directement plutôt que de moyenner les départements.
3. **Prix « actuels » d'une station** : `prix_station_dernier` contient aussi des stations
   fermées ou muettes depuis longtemps. Garde `jour >= DATE '2026-12-09'` (dernière semaine).
4. **Villes** : casse incohérente, arrondissements à Paris, Lyon et Marseille. Utilise
   `ILIKE` ou le code de département.
5. **Pourcentages déjà multipliés par 100** dans `pct_en_rupture` et `surcout_pct` : ne pas
   remultiplier.
6. **Mois** : premier jour du mois. Le dernier mois (décembre 2026) est incomplet
   (jusqu'au 16).
7. **Petits effectifs** : un prix médian départemental de l'E85 ou du GPLc peut reposer sur
   quelques stations ; regarde `nb_stations` avant de conclure.
8. **Ce qui n'existe pas** : volumes vendus, marques, enseignes, prix du baril, taxes. Si la
   question en dépend, réponds que la base ne contient pas cette information.

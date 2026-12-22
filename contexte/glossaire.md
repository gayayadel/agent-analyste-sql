# Glossaire

Chaque entrée donne le sens du mot dans la base et la traduction en SQL.

## Carburants

- **Gazole** — synonymes : *diesel*, *gasoil*, *gas-oil*, *GO*, *B7*. Valeur : `carburant = 'Gazole'`.
- **E10** — synonymes : *SP95-E10*, *sans plomb 95 E10*, *essence E10*. Valeur : `'E10'`.
- **SP95** — *sans plomb 95* sans éthanol (E5). Valeur : `'SP95'`. Si la question dit seulement
  « SP95 » ou « sans plomb 95 » sans préciser, utilise `'SP95'` et signale que l'E10 existe aussi.
- **SP98** — *sans plomb 98*, *super 98*. Valeur : `'SP98'`.
- **E85** — *superéthanol*, *bioéthanol*. Valeur : `'E85'`.
- **GPLc** — *GPL*, *gaz de pétrole liquéfié*. Valeur : `'GPLc'`.
- **Essence** (sans précision) — ambigu : SP95, E10 et SP98 sont des essences. Le plus
  vendu est l'E10 : utilise `'E10'` et dis-le dans la réponse.
- **Les carburants** (sans précision) — tous : ne filtre pas sur `carburant`, mais groupe par
  `carburant` pour ne jamais mélanger les prix de deux carburants.

## Prix et statistiques

- **Prix** (sans précision) — au niveau national ou départemental : le **prix médian**
  (`prix_median`). Au niveau d'une station : `prix_litre` ou `prix_moyen`.
- **Prix moyen** — `prix_moyen` (seulement dans `prix_national_jour` et `prix_station_mois`).
- **Médiane** — la moitié des stations sont moins chères. Moins sensible aux valeurs extrêmes
  que la moyenne.
- **10e / 90e centile** (*p10*, *p90*) — `prix_p10` / `prix_p90` : 10 % des stations sont moins
  chères que `prix_p10`, 10 % plus chères que `prix_p90`.
- **Écart de prix**, **dispersion** — `prix_p90 - prix_p10`.
- **Le moins cher / le plus cher** — `ORDER BY prix ASC / DESC LIMIT n`. Pour une station,
  limite-toi aux prix récents (voir *actuel*).
- **Hausse / baisse / variation** — différence entre deux dates ou deux mois ; en pourcentage :
  `(prix_fin / prix_debut - 1) * 100`.
- **Record**, **plus haut**, **plus bas** — `max()` / `min()` sur la période, avec la date
  (`arg_max(jour, prix_median)`).

## Temps

- **Aujourd'hui**, **actuel**, **en ce moment**, **dernier prix** — le dernier jour de la base,
  **2026-12-16** (ou le dernier mois, 2026-12-01). Ne pas utiliser `current_date`.
- **Cette année** — 2026 (données jusqu'au 16 décembre). **L'an dernier** — 2025.
- **Cet été** — juin à août 2026. **Cet hiver** — décembre 2025 à février 2026.
- **Sur un mois** — dans les tables mensuelles, `mois` est le **premier jour du mois** :
  « en mars 2025 » s'écrit `mois = DATE '2025-03-01'`.
- **Jour de la semaine** — `jour_semaine` : 0 = dimanche, 1 = lundi, 2 = mardi, 3 = mercredi,
  4 = jeudi, 5 = vendredi, 6 = samedi. Traduis toujours le numéro en nom de jour dans la réponse.

## Géographie

- **Département** — `code_departement` (texte : `'01'`, `'2A'`, `'2B'`, `'75'`) ou
  `nom_departement`. Préfère le code quand tu le connais.
- **Région** — `nom_region` (13 régions métropolitaines, accents inclus : `'Île-de-France'`,
  `'Provence-Alpes-Côte d''Azur'`).
- **Paris** — utilise `code_departement = '75'` : la colonne `ville` contient `PARIS`, `Paris`,
  `PARIS 13`, `PARIS 17E ARRONDISSEMENT`...
- **Ville** — la casse varie : compare toujours avec `ville ILIKE 'lyon%'` ou
  `upper(ville) = 'LYON'`, jamais avec `=` seul.
- **Autoroute** — `stations.type_route = 'autoroute'` ; le reste est `'route'`.
- **Province** — hors Île-de-France.

## Ruptures

- **Rupture**, **pénurie**, **à sec** — une station qui distribue un carburant mais n'en a plus.
  Mesure : `ruptures_jour.pct_en_rupture`, la part des stations en rupture à midi, **déjà en
  pourcentage** (2.5 = 2,5 %).
- **Rupture totale** — n'existe pas dans la base ; ne pas confondre avec un carburant arrêté.

## Services

- **24 h/24**, **automate**, **carte bancaire la nuit** — `stations.automate_24_24 = true`.
- **Services** — seul le nombre est disponible (`nb_services`), pas la liste détaillée.

## Ce que la base ne contient pas

- **Enseigne**, **marque**, **réseau**, *Total*, *TotalEnergies*, *Leclerc*, *Carrefour*, *Intermarché*,
  *Esso*, *BP*, *Shell*, *Auchan*, *Super U* — la base ne contient **aucune** information sur les
  enseignes : réponds que l'information n'est pas disponible, sans proposer une autre réponse.
- **Volumes**, **ventes**, *litres vendus*, *consommation*, *quantité vendue* — non disponibles.
- **Baril**, **Brent**, *pétrole brut*, *cours du pétrole* — non disponibles (seuls les prix à la pompe le sont).
- **Taxes**, *TICPE*, *TVA*, *marge* — non disponibles.


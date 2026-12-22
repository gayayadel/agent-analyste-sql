"""Construit la base compacte de l'agent à partir de l'entrepôt du projet
`pipeline-prix-carburants` (marts dbt) et l'exporte en Parquet dans `data/`.

    python scripts/build_dataset.py ../pipeline-prix-carburants/data/warehouse.duckdb

Seules des tables agrégées et le référentiel des stations sont exportés : quelques
Mo, versionnables, au lieu de 1,2 Go pour l'entrepôt complet.
"""

import sys
from pathlib import Path

import duckdb

OUT = Path(__file__).resolve().parents[1] / "data"

EXPORTS = {
    "stations": """
        SELECT station_id, ville, code_postal, adresse, code_departement, nom_departement,
               nom_region, type_route, automate_24_24, nb_services, latitude, longitude
        FROM marts.dim_stations""",
    "departements": "SELECT * FROM main.departements",
    "prix_national_jour": "SELECT * FROM marts.mart_prix_national_jour",
    "prix_departement_mois": "SELECT * FROM marts.mart_prix_departement_mois",
    "prime_autoroute_mois": "SELECT * FROM marts.mart_prime_autoroute",
    "ruptures_jour": "SELECT * FROM marts.mart_ruptures_jour",
    "rythme_changements": "SELECT * FROM marts.mart_rythme_changements",
    # dernier prix connu de chaque carburant dans chaque station
    "prix_station_dernier": """
        SELECT station_id, carburant, arg_max(prix_litre, jour) AS prix_litre,
               max(jour) AS jour
        FROM marts.fct_prix_journalier
        GROUP BY ALL""",
    # moyenne mensuelle par station : permet les questions sur une ville ou une station
    "prix_station_mois": """
        SELECT station_id, carburant, date_trunc('month', jour)::DATE AS mois,
               round(avg(prix_litre), 4) AS prix_moyen
        FROM marts.fct_prix_journalier
        GROUP BY ALL""",
}


def main(warehouse: str) -> None:
    OUT.mkdir(exist_ok=True)
    con = duckdb.connect(warehouse, read_only=True)
    for name, query in EXPORTS.items():
        path = OUT / f"{name}.parquet"
        con.execute(f"COPY ({query}) TO '{path.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
        n = con.execute(f"SELECT count(*) FROM '{path.as_posix()}'").fetchone()[0]
        print(f"{name:24s} {n:>10,} lignes  {path.stat().st_size / 1e6:6.2f} Mo")


if __name__ == "__main__":
    main(sys.argv[1])

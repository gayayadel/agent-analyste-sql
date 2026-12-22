"""La couche de contexte est testée comme du code : si une fiche ment, le test échoue."""

import re

import pytest

from agent_sql import catalog
from agent_sql.database import Database


@pytest.fixture(scope="module")
def db():
    return Database()


@pytest.mark.parametrize("fichier", catalog.list_files())
def test_toutes_les_requetes_du_contexte_s_executent(db, fichier):
    for sql in catalog.sql_blocks(catalog.read(fichier)):
        assert db.query(sql).rows, f"requête sans résultat dans {fichier} :\n{sql}"


@pytest.mark.parametrize("table", catalog.tables())
def test_les_fiches_decrivent_exactement_les_colonnes_reelles(db, table):
    doc = catalog.read(f"tables/{table}.md")
    documented = set()
    for cell in re.findall(r"^\| (`[^|]+`) \|", doc, flags=re.M):
        documented |= {c.strip(" `") for c in cell.split(",")}
    assert documented == set(db.columns(table))


def test_l_index_reference_toutes_les_tables_et_fichiers():
    index = catalog.read("index.md")
    for table in catalog.tables():
        assert f"`{table}`" in index
    for f in ("glossaire.md", "regles.md", "exemples.md"):
        assert f in index


def test_glossaire_synonymes():
    assert "'Gazole'" in catalog.search_glossary("diesel")
    assert "'E85'" in catalog.search_glossary("superethanol")  # sans accent
    assert "aucune entrée" in catalog.search_glossary("kérosène")
    assert "ILIKE" in catalog.search_glossary("Nantes")


@pytest.mark.parametrize("nom", ["../pyproject.toml", "../../README.md", "/etc/passwd", "x.md"])
def test_lecture_limitee_au_dossier_contexte(nom):
    with pytest.raises(FileNotFoundError):
        catalog.read(nom)


def test_raccourcis_de_lecture():
    assert catalog.read("stations") == catalog.read("tables/stations.md")
    assert catalog.read("glossaire") == catalog.read("glossaire.md")


def test_selection_du_contexte():
    ctx = catalog.relevant_context("Combien de stations d'autoroute y a-t-il ?")
    assert "Fiche de la table stations" in ctx
    assert "**Autoroute**" in ctx  # entrée du glossaire
    assert "'Gazole'" in catalog.relevant_context("prix du diesel")  # synonyme


def test_selection_vide_pour_une_question_hors_sujet():
    assert "Glossaire" not in catalog.relevant_context("météo à Brest")

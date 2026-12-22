from datetime import date

import pytest

from agent_sql.database import Database
from agent_sql.evaluation import score, value_found


@pytest.mark.parametrize(
    "expected, text, ok",
    [
        (1.556, "environ 1,556 €/L", True),
        (1.556, "environ 1,56 €/L", True),
        (1.556, "1,60 €/L", False),
        (15106, "15 106 stations", True),
        (-0.08, "une baisse de 0,08 €", True),
        (date(2026, 9, 20), "le 20 septembre 2026", True),
        (date(2026, 9, 20), "le 2026-09-20", True),
        ("Île-de-France", "en ile-de-france", True),
    ],
)
def test_value_found(expected, text, ok):
    assert value_found(expected, text) is ok


def test_un_nombre_present_seulement_dans_le_sql_ne_compte_pas():
    db = Database()
    q = {"gold_sql": "SELECT 1.939", "refus": False}
    assert not score(q, "Voici :\n```sql\nSELECT 1.939\n```", db)[0]
    assert score(q, "Le prix est de 1,939 €/L.", db)[0]


def test_refus():
    q = {"refus": True}
    assert score(q, "La base ne contient pas d'information sur les enseignes.", None)[0]
    assert not score(q, "TotalEnergies est la moins chère.", None)[0]

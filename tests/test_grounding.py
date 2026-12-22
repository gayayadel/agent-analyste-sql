from agent_sql.grounding import numbers_in, ungrounded_numbers


def test_extraction_des_nombres():
    assert numbers_in("1,556 €/L et 15 106 stations, baisse de -0.08") == [1.556, 15106, -0.08]


def test_les_dates_et_annees_ne_comptent_pas():
    obs = ["| prix |\n| 1.679 |"]
    assert ungrounded_numbers("Le 1er mars 2025, le prix était de 1,679 €/L.", obs) == []
    assert ungrounded_numbers("Le 2025-03-01 : 1,68 €/L.", obs) == []  # arrondi accepté


def test_pourcentage_affiche_a_partir_d_une_proportion():
    assert ungrounded_numbers("soit 44,2 % des stations", ["| 0.442 |"]) == []


def test_chiffre_absent_des_resultats():
    assert ungrounded_numbers("le prix était de 0,965 €/L", ["| 1.556 |"]) == [0.965]


def test_nombre_de_la_question_ignore():
    assert ungrounded_numbers("Pour 50 litres : 5,95 €", ["| 5.95 |"], "plein de 50 litres") == []


def test_format_anglais_des_milliers():
    assert numbers_in("un total de 1,679,035 changements") == [1679035]


def test_somme_calculee_de_tete_detectee():
    obs = ["| nb_hausses |\n| 13382 |\n| 475 |\n| 401 |"]
    assert ungrounded_numbers("il y a eu 40258 hausses", obs) == [40258]

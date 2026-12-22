"""Boucle de l'agent testée avec un faux LLM scripté (aucun modèle requis)."""

from agent_sql.agent import Agent, BaselineSQL, LLMReply, ToolCall


class ScriptedLLM:
    def __init__(self, replies):
        self.replies = list(replies)
        self.seen = []

    def chat(self, messages, tools):
        self.seen.append(list(messages))
        return self.replies.pop(0)


def call(name, **args):
    return LLMReply("", [ToolCall(name, args)])


def test_l_agent_se_corrige_apres_une_erreur_sql():
    llm = ScriptedLLM(
        [
            call("chercher_glossaire", terme="diesel"),
            call("executer_sql", requete="SELECT prix FROM prix_national_jour"),  # colonne fausse
            call(
                "executer_sql",
                requete="SELECT round(prix_median, 3) FROM prix_national_jour "
                "WHERE carburant = 'Gazole' AND jour = DATE '2026-12-16'",
            ),
            call("repondre", reponse="1,939 €/L", requete_sql="SELECT ..."),
        ]
    )
    res = Agent(llm).ask("prix du diesel ?")
    assert [s.tool for s in res.steps] == ["chercher_glossaire", "executer_sql", "executer_sql"]
    assert res.sql_errors == 1 and res.answer == "1,939 €/L"
    # l'erreur DuckDB a bien été renvoyée au modèle
    tool_msgs = [m for m in llm.seen[2] if m["role"] == "tool"]
    assert tool_msgs[-1]["content"].startswith("ERREUR")


def test_le_prompt_systeme_contient_l_index_du_contexte():
    llm = ScriptedLLM([LLMReply("Voici une réponse libre et complète.", [])])
    Agent(llm, max_nudges=0).ask("?")
    assert "Fichiers de contexte" in llm.seen[0][0]["content"]


def test_reponse_en_texte_libre_reprend_la_derniere_requete():
    llm = ScriptedLLM(
        [
            call("executer_sql", requete="SELECT count(*) FROM stations"),
            LLMReply("Il y a 15 106 stations.", []),
        ]
    )
    res = Agent(llm, max_nudges=0).ask("combien ?")
    assert res.stopped_reason == "texte" and res.sql == "SELECT count(*) FROM stations"


def test_nombre_d_etapes_borne():
    llm = ScriptedLLM([call("lire_contexte", fichier="glossaire.md")] * 3)
    res = Agent(llm, max_steps=3).ask("?")
    assert res.stopped_reason == "max_steps" and res.answer is None


def test_outil_dangereux_refuse_sans_planter():
    llm = ScriptedLLM(
        [
            call("executer_sql", requete="DROP TABLE stations"),
            call("lire_contexte", fichier="../pyproject.toml"),
            LLMReply("Voici la fin de la réponse.", []),
        ]
    )
    res = Agent(llm, max_nudges=0).ask("?")
    assert [s.ok for s in res.steps] == [False, False]


def test_baseline_execute_la_requete_generee():
    llm = ScriptedLLM([LLMReply("```sql\nSELECT count(*) AS n FROM stations\n```", [])])
    res = BaselineSQL(llm).ask("combien de stations ?")
    assert "15106" in res.answer


def test_texte_sans_outil_relance_le_modele():
    llm = ScriptedLLM(
        [
            LLMReply("Je vais chercher le prix.", []),  # intention, pas une réponse
            call("executer_sql", requete="SELECT count(*) FROM stations"),
            call(
                "repondre", reponse="15 106 stations", requete_sql="SELECT count(*) FROM stations"
            ),
        ]
    )
    res = Agent(llm).ask("combien ?")
    assert res.nudges == 1 and res.answer == "15 106 stations"
    assert llm.seen[1][-1]["content"].startswith("[Rappel]")


def test_erreur_de_colonne_donne_les_vraies_colonnes():
    llm = ScriptedLLM(
        [
            call("executer_sql", requete="SELECT departement FROM stations"),
            LLMReply("Voici la fin de la réponse.", []),
        ]
        + [LLMReply("Voici la fin de la réponse.", [])] * 2
    )
    res = Agent(llm).ask("?")
    assert "Colonnes de stations : station_id, ville" in res.steps[0].observation


def test_pseudo_appel_ecrit_en_texte_est_recupere():
    llm = ScriptedLLM(
        [
            call("executer_sql", requete="SELECT count(*) FROM stations"),
            LLMReply(
                'repondre("Il y a 15 106 stations en France.", "SELECT count(*) FROM stations")', []
            ),
        ]
    )
    res = Agent(llm).ask("combien ?")
    assert res.answer == "Il y a 15 106 stations en France."


def test_reponse_vide_declenche_une_finalisation_sans_outils():
    llm = ScriptedLLM(
        [
            call("executer_sql", requete="SELECT count(*) FROM stations"),
            LLMReply("repondre", []),
            LLMReply("La base compte 15 106 stations.", []),
        ]
    )
    res = Agent(llm).ask("combien ?")
    assert res.answer == "La base compte 15 106 stations." and res.stopped_reason == "finalisation"
    assert res.nudges == 0  # pas de relance : une requête avait déjà réussi


def test_sql_ecrit_dans_le_texte_est_execute():
    llm = ScriptedLLM(
        [
            LLMReply("Je lance :\n```sql\nSELECT count(*) AS n FROM stations\n```", []),
            LLMReply("La base compte 15 106 stations.", []),
        ]
    )
    res = Agent(llm).ask("combien ?")
    assert res.implicit_calls == 1 and res.steps[0].ok
    assert res.answer == "La base compte 15 106 stations." and not res.ungrounded


def test_requete_identique_en_echec_n_est_pas_relancee():
    bad = call("executer_sql", requete="SELECT jour FROM prix_departement_mois")
    llm = ScriptedLLM([bad, bad, bad, bad])
    res = Agent(llm).ask("?")
    assert res.repeats == 3 and res.stopped_reason == "boucle"
    assert res.answer.startswith("Je n'ai pas pu")


def test_pas_de_finalisation_sans_requete_reussie():
    # le modèle ne fait rien d'utile puis renvoie une réponse vide : pas d'invention possible
    llm = ScriptedLLM([LLMReply("", [])] * 3)
    res = Agent(llm).ask("?")
    assert res.answer.startswith("Je n'ai pas pu")


def test_chiffre_invente_detecte():
    llm = ScriptedLLM(
        [
            call("executer_sql", requete="SELECT count(*) AS n FROM stations"),
            LLMReply("Il y a 15 106 stations, dont 1 234 sur autoroute.", []),
        ]
    )
    res = Agent(llm).ask("combien ?")
    assert res.ungrounded == [1234.0]

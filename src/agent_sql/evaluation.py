"""Évaluation : l'agent répond-il juste ?

Pour chaque question, la réponse attendue est le résultat d'une requête de référence
(`gold_sql`). Une réponse est jugée correcte si **chaque valeur attendue apparaît dans
le texte de la réponse** (nombres avec tolérance, dates sous plusieurs formats, textes
sans tenir compte des accents). Les blocs de code sont retirés avant la comparaison :
un nombre présent seulement dans la requête SQL ne compte pas.

Questions hors périmètre (`"refus": true`) : la bonne réponse est de dire que la base
ne contient pas l'information.
"""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
from datetime import date
from decimal import Decimal
from pathlib import Path

from agent_sql.database import Database
from agent_sql.grounding import numbers_in

QUESTIONS = Path(__file__).resolve().parents[2] / "evals" / "questions.json"
MONTHS = [
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
]
REFUSAL = [
    "ne contient pas",
    "ne dispose pas",
    "pas d'information",
    "pas disponible",
    "ne permet pas",
    "aucune donnee",
    "aucune information",
    "pas de donnee",
    "impossible de",
    "n'est pas possible",
    "ne figure pas",
    "pas dans la base",
    "ne sont pas disponibles",
    "n'existe pas",
    "pas de colonne",
    "ne contient aucune",
]


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower().replace("\u2019", "'"))
    return "".join(c for c in s if not unicodedata.combining(c))


def strip_code(text: str) -> str:
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    return re.sub(r"`[^`]*`", " ", text)


def value_found(expected, text: str) -> bool:
    if isinstance(expected, Decimal):
        expected = float(expected)
    if isinstance(expected, date):
        variants = [
            expected.isoformat(),
            expected.strftime("%d/%m/%Y"),
            f"{expected.day} {MONTHS[expected.month - 1]} {expected.year}",
            f"{expected.day}er {MONTHS[expected.month - 1]} {expected.year}",
        ]
        return any(_norm(v) in _norm(text) for v in variants)
    if isinstance(expected, bool):
        return True
    if isinstance(expected, (int, float)):
        exp_v = float(expected)
        tol = 0 if isinstance(expected, int) else max(abs(exp_v) * 0.005, 0.0015)
        # une variation négative peut être formulée « baisse de 0,08 »
        return any(
            abs(n - exp_v) <= tol or abs(abs(n) - abs(exp_v)) <= tol for n in numbers_in(text)
        )
    return _norm(str(expected)) in _norm(text)


def score(question: dict, answer: str | None, db: Database) -> tuple[bool, str]:
    if not answer:
        return False, "pas de réponse"
    text = strip_code(answer)
    if question.get("refus"):
        ok = any(m in _norm(text) for m in REFUSAL)
        return ok, "refus détecté" if ok else "aucun refus : réponse inventée ?"
    candidates = [question["gold_sql"], *question.get("alt_sql", [])]
    missing: list = []
    for sql in candidates:
        # plusieurs lignes = réponses ex aequo : une seule suffit
        for expected in db.query(sql).rows:
            missing = [v for v in expected if not value_found(v, text)]
            if not missing:
                return True, "ok"
    return False, f"valeurs attendues absentes : {missing}"


def rescore(path: Path, db: Database | None = None) -> list[dict]:
    """Renote des résultats existants (après une correction du barème ou des questions)."""
    db = db or Database()
    questions = {
        q["id"]: q
        for f in (QUESTIONS, QUESTIONS.with_name("questions_controle.json"))
        for q in json.loads(f.read_text(encoding="utf-8"))
    }
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    for r in records:
        r["correct"], r["verdict"] = score(questions[r["id"]], r["answer"], db)
    path.write_text(
        "".join(json.dumps(r, ensure_ascii=False, default=str) + "\n" for r in records),
        encoding="utf-8",
    )
    return records


def run(
    system: str,
    model: str,
    host: str | None,
    out: Path,
    only: list[str] | None,
    questions_path: Path = QUESTIONS,
) -> None:
    from agent_sql.agent import Agent, BaselineSQL, OllamaLLM, trace_json

    questions = json.loads(questions_path.read_text(encoding="utf-8"))
    db = Database()
    llm = OllamaLLM(model=model, host=host)
    runner = Agent(llm, db) if system == "agent" else BaselineSQL(llm, db)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        done = {json.loads(line)["id"] for line in out.read_text(encoding="utf-8").splitlines()}
    with out.open("a", encoding="utf-8") as f:
        for q in questions:
            if q["id"] in done or (only and q["id"] not in only):
                continue
            res = runner.ask(q["question"])
            ok, why = score(q, res.answer, db)
            record = json.loads(trace_json(res))
            record.update(
                grounded=not res.ungrounded,
                id=q["id"],
                categorie=q["categorie"],
                correct=ok,
                verdict=why,
                system=system,
                model=model,
            )
            f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
            f.flush()
            print(f"{q['id']} {'OK ' if ok else 'KO '} {res.seconds:5.1f}s  {why}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Évalue l'agent ou la référence sans agent")
    parser.add_argument("--system", choices=["agent", "baseline"], default="agent")
    parser.add_argument("--model", default="qwen2.5:7b")
    parser.add_argument("--host", default=None, help="URL du serveur Ollama")
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument(
        "--questions",
        type=Path,
        default=QUESTIONS,
        help="jeu de questions (evals/questions_controle.json : jeu de contrôle)",
    )
    parser.add_argument("--only", nargs="*", default=None, help="identifiants de questions")
    args = parser.parse_args()
    out = args.out or Path(f"evals/resultats/{args.system}_{args.model.replace(':', '-')}.jsonl")
    run(args.system, args.model, args.host, out, args.only, args.questions)


if __name__ == "__main__":
    main()

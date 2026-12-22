"""Agent analyste : boucle « raisonner -> appeler un outil -> observer » avec un LLM local.

Le modèle n'a accès qu'à quatre outils :

* `lire_contexte(fichier)`      lit un fichier de la couche de contexte
* `chercher_glossaire(terme)`   retrouve le sens d'un mot-clé
* `executer_sql(requete)`       exécute une requête en lecture seule (garde-fous inclus)
* `repondre(reponse, requete_sql)`  termine avec la réponse et la requête qui la justifie

Les erreurs d'outil (SQL invalide, table inconnue...) sont renvoyées au modèle comme
observations : c'est ce qui lui permet de se corriger.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from typing import Protocol

from agent_sql import catalog
from agent_sql.database import Database, UnsafeQuery
from agent_sql.grounding import ungrounded_numbers

SYSTEM_PROMPT = """Tu es un analyste de données. Tu réponds à des questions sur les prix des
carburants en France en interrogeant une base DuckDB avec les outils fournis.

Règles :
- Appuie chaque chiffre de ta réponse sur une requête que tu as exécutée avec `executer_sql`.
- Consulte le glossaire pour les mots ambigus et la fiche d'une table avant de l'utiliser.
- Si une requête échoue, lis l'erreur, corrige la requête et réessaie.
- Termine toujours en appelant `repondre`, avec une réponse courte en français (chiffres,
  unités, période) et la requête SQL finale qui la justifie.
- Si la base ne permet pas de répondre, dis-le dans `repondre` au lieu d'inventer.

Voici le fichier d'entrée du contexte (contexte/index.md) :

{index}

Et les règles (contexte/regles.md) :

{regles}
"""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "lire_contexte",
            "description": "Lit un fichier de contexte : 'glossaire.md', 'exemples.md', "
            "'regles.md' ou la fiche d'une table, par exemple 'tables/stations.md'.",
            "parameters": {
                "type": "object",
                "properties": {"fichier": {"type": "string", "description": "nom du fichier"}},
                "required": ["fichier"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "chercher_glossaire",
            "description": "Cherche un mot-clé dans le glossaire (synonymes, sens, SQL).",
            "parameters": {
                "type": "object",
                "properties": {"terme": {"type": "string", "description": "mot à chercher"}},
                "required": ["terme"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "executer_sql",
            "description": "Exécute UNE requête SELECT DuckDB en lecture seule et renvoie "
            "le résultat sous forme de tableau.",
            "parameters": {
                "type": "object",
                "properties": {"requete": {"type": "string", "description": "requête SQL"}},
                "required": ["requete"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "repondre",
            "description": "Donne la réponse finale à l'utilisateur et termine.",
            "parameters": {
                "type": "object",
                "properties": {
                    "reponse": {"type": "string", "description": "réponse en français"},
                    "requete_sql": {
                        "type": "string",
                        "description": "requête SQL qui justifie la réponse",
                    },
                },
                "required": ["reponse", "requete_sql"],
            },
        },
    },
]


@dataclass
class ToolCall:
    name: str
    arguments: dict


@dataclass
class LLMReply:
    content: str
    tool_calls: list[ToolCall]


class LLM(Protocol):
    def chat(self, messages: list[dict], tools: list[dict] | None) -> LLMReply: ...


class OllamaLLM:
    """Modèle local servi par Ollama (gratuit, aucune donnée ne quitte la machine)."""

    def __init__(
        self,
        model: str = "qwen2.5:7b",
        host: str | None = None,
        temperature: float = 0.0,
        num_ctx: int = 16384,
        num_predict: int = 1024,
    ):
        import ollama

        self.model = model
        self.client = ollama.Client(host=host)
        # num_predict borne chaque réponse : un petit modèle peut boucler indéfiniment
        self.options = {
            "temperature": temperature,
            "num_ctx": num_ctx,
            "seed": 0,
            "num_predict": num_predict,
        }

    def chat(self, messages: list[dict], tools: list[dict] | None) -> LLMReply:
        resp = self.client.chat(
            model=self.model, messages=messages, tools=tools, options=self.options
        )
        msg = resp.message
        calls = [
            ToolCall(c.function.name, dict(c.function.arguments or {}))
            for c in (msg.tool_calls or [])
        ]
        return LLMReply(msg.content or "", calls)


@dataclass
class Step:
    tool: str
    arguments: dict
    observation: str
    ok: bool


@dataclass
class AgentResult:
    question: str
    answer: str | None
    sql: str | None
    steps: list[Step] = field(default_factory=list)
    seconds: float = 0.0
    stopped_reason: str = "repondre"
    nudges: int = 0
    implicit_calls: int = 0
    repeats: int = 0
    ungrounded: list[float] = field(default_factory=list)

    @property
    def sql_errors(self) -> int:
        return sum(1 for s in self.steps if s.tool == "executer_sql" and not s.ok)


NUDGE = (
    "[Rappel] Tu n'as appelé aucun outil. Si tu as la réponse, appelle maintenant `repondre` "
    "avec la réponse et la requête SQL qui la justifie. Sinon, continue avec les outils "
    "(`lire_contexte`, `chercher_glossaire`, `executer_sql`) au lieu d'annoncer ce que tu "
    "vas faire."
)


FINALIZE = (
    "Rédige maintenant la réponse finale pour l'utilisateur, en français, en une à trois "
    "phrases, avec les chiffres, leurs unités et la période, à partir des résultats obtenus. "
    "N'appelle plus d'outil."
)


REPEATED = (
    "ERREUR : cette requête a déjà échoué à l'identique. Ne la relance pas : relis l'erreur "
    "précédente et la liste des colonnes, puis écris une requête différente."
)
NO_RESULT = "Je n'ai pas pu obtenir de résultat fiable pour répondre à cette question."


def norm_sql(sql: str) -> str:
    return re.sub(r"\s+", " ", sql or "").strip().rstrip(";").lower()


def first_sql_block(text: str) -> str | None:
    m = re.search(r"```sql\s*(.+?)```", text or "", flags=re.S | re.I)
    return m.group(1).strip() if m else None


def is_degenerate(text: str) -> bool:
    plain = re.sub(r"```.*?```", "", text, flags=re.S).strip()
    return len(plain) < 15 or bool(re.match(r"^\W*repondre\b", plain, flags=re.I))


def extract_pseudo_call(text: str) -> str | None:
    """`repondre("La réponse...", "SELECT ...")` écrit en texte : on récupère la réponse."""
    m = re.match(r"^\W*repondre\s*\(\s*(['\"])(.+?)\1", text.strip(), flags=re.S | re.I)
    return m.group(2).strip() if m and len(m.group(2)) >= 15 else None


class Agent:
    def __init__(
        self,
        llm: LLM,
        db: Database | None = None,
        max_steps: int = 12,
        max_nudges: int = 2,
        retrieval: bool = True,
    ):
        self.llm = llm
        self.db = db or Database()
        self.max_steps = max_steps
        self.max_nudges = max_nudges
        self.retrieval = retrieval
        self.system = SYSTEM_PROMPT.format(
            index=catalog.read("index.md"), regles=catalog.read("regles.md")
        )

    def _run_tool(self, call: ToolCall) -> tuple[str, bool]:
        args = call.arguments
        try:
            if call.name == "lire_contexte":
                return catalog.read(str(args.get("fichier", ""))), True
            if call.name == "chercher_glossaire":
                return catalog.search_glossary(str(args.get("terme", ""))), True
            if call.name == "executer_sql":
                return self.db.query(str(args.get("requete", ""))).to_markdown(), True
            return f"outil inconnu : {call.name}", False
        except UnsafeQuery as exc:
            return (
                f"ERREUR : {exc}. Pour connaître les colonnes d'une table, lis sa fiche "
                "avec lire_contexte('tables/<table>.md')."
            ), False
        except (FileNotFoundError, KeyError) as exc:
            return f"ERREUR : {exc}", False
        except Exception as exc:  # erreur DuckDB (colonne inconnue, type...) : on la montre
            msg = f"ERREUR : {type(exc).__name__}: {str(exc).splitlines()[0]}"
            return msg + self._schema_hint(str(args.get("requete", ""))), False

    def _finalize(self, messages: list[dict], reply: LLMReply) -> str:
        """Dernier appel sans outils : force une réponse rédigée."""
        final = self.llm.chat(
            [
                *messages,
                {"role": "assistant", "content": reply.content},
                {"role": "user", "content": FINALIZE},
            ],
            None,
        )
        return final.content.strip()

    def _schema_hint(self, sql: str) -> str:
        """Message d'erreur utile : les vraies colonnes des tables citées dans la requête."""
        try:
            import sqlglot
            from sqlglot import exp

            used = {t.name for t in sqlglot.parse_one(sql, read="duckdb").find_all(exp.Table)}
        except Exception:
            used = set()
        known = [t for t in catalog.tables() if t in used]
        if not known:
            return f"\nTables disponibles : {', '.join(catalog.tables())}."
        return "".join(f"\nColonnes de {t} : {', '.join(self.db.columns(t))}." for t in known)

    def ask(self, question: str) -> AgentResult:
        start = time.perf_counter()
        messages = [
            {"role": "system", "content": self.system},
            {"role": "user", "content": self._user_message(question)},
        ]
        result = AgentResult(question, None, None)
        last_ok_sql: str | None = None
        failed_sql: set[str] = set()
        nudges = 0
        for _ in range(self.max_steps):
            reply = self.llm.chat(messages, TOOLS)
            calls = reply.tool_calls
            if not calls:
                sql_in_text = first_sql_block(reply.content)
                if sql_in_text and last_ok_sql is None:
                    # Le modèle a écrit la requête dans son texte au lieu d'appeler l'outil
                    # (fréquent avec les petits modèles) : on l'exécute pour lui.
                    calls = [ToolCall("executer_sql", {"requete": sql_in_text})]
                    result.implicit_calls += 1
                elif last_ok_sql is None and nudges < self.max_nudges:
                    # Texte sans outil ET aucune requête réussie : c'est une intention
                    # (« je vais chercher... »), pas une réponse. On relance le modèle.
                    nudges += 1
                    result.nudges = nudges
                    messages.append({"role": "assistant", "content": reply.content})
                    messages.append({"role": "user", "content": NUDGE})
                    continue
                else:
                    self._finish_from_text(result, messages, reply, last_ok_sql)
                    break
            messages.append(
                {
                    "role": "assistant",
                    "content": reply.content,
                    "tool_calls": [
                        {"function": {"name": c.name, "arguments": c.arguments}} for c in calls
                    ],
                }
            )
            done = False
            for call in calls:
                if call.name == "repondre":
                    result.answer = str(call.arguments.get("reponse", "")).strip()
                    result.sql = str(call.arguments.get("requete_sql", "")).strip() or last_ok_sql
                    done = True
                    break
                sql_key = norm_sql(str(call.arguments.get("requete", "")))
                if call.name == "executer_sql" and sql_key in failed_sql:
                    observation, ok = REPEATED, False
                    result.repeats += 1
                else:
                    observation, ok = self._run_tool(call)
                result.steps.append(Step(call.name, call.arguments, observation, ok))
                if call.name == "executer_sql":
                    if ok:
                        last_ok_sql = call.arguments.get("requete")
                    else:
                        failed_sql.add(sql_key)
                messages.append({"role": "tool", "tool_name": call.name, "content": observation})
            if done or result.repeats >= 3:
                if not done:
                    result.stopped_reason = "boucle"
                    result.answer = NO_RESULT
                break
        else:
            result.stopped_reason = "max_steps"
            result.sql = last_ok_sql
        observations = [s.observation for s in result.steps if s.tool == "executer_sql" and s.ok]
        result.ungrounded = ungrounded_numbers(result.answer or "", observations, question)
        result.seconds = time.perf_counter() - start
        return result

    def _user_message(self, question: str) -> str:
        if not self.retrieval:
            return question
        ctx = catalog.relevant_context(question)
        if not ctx:
            return question
        return (
            f"{question}\n\n---\nExtraits du contexte sélectionnés automatiquement pour cette "
            "question (tu peux en lire d'autres avec les outils) :\n\n" + ctx
        )

    def _finish_from_text(
        self, result: AgentResult, messages: list[dict], reply: LLMReply, last_ok_sql: str | None
    ) -> None:
        answer = reply.content.strip()
        result.stopped_reason = "texte"
        if is_degenerate(answer):
            # réponse vide ou pseudo-appel écrit en texte (« repondre(...) »)
            result.stopped_reason = "finalisation"
            answer = extract_pseudo_call(answer)
            if not answer:
                # sans requête réussie, une réponse rédigée serait forcément inventée
                answer = self._finalize(messages, reply) if last_ok_sql else NO_RESULT
        result.answer, result.sql = answer, last_ok_sql


class BaselineSQL:
    """Référence sans agent : une seule génération de SQL, sans outils ni correction,
    avec les fiches des tables dans le prompt. Sert à mesurer l'apport de la boucle."""

    def __init__(self, llm: LLM, db: Database | None = None):
        self.llm = llm
        self.db = db or Database()
        cards = "\n\n".join(catalog.read(t) for t in catalog.tables())
        self.system = (
            "Écris UNE requête SQL DuckDB qui répond à la question. Réponds uniquement par "
            "la requête, sans explication ni balises.\n\n" + cards
        )

    def ask(self, question: str) -> AgentResult:
        start = time.perf_counter()
        reply = self.llm.chat(
            [{"role": "system", "content": self.system}, {"role": "user", "content": question}],
            None,
        )
        sql = reply.content.strip().removeprefix("```sql").removeprefix("```")
        sql = sql.removesuffix("```").strip()
        res = AgentResult(question, None, sql, seconds=time.perf_counter() - start)
        try:
            res.answer = self.db.query(sql).to_markdown()
        except Exception as exc:
            res.answer = None
            res.steps.append(Step("executer_sql", {"requete": sql}, str(exc), False))
        return res


def trace_json(res: AgentResult) -> str:
    return json.dumps(
        {
            "question": res.question,
            "answer": res.answer,
            "sql": res.sql,
            "seconds": round(res.seconds, 1),
            "stopped": res.stopped_reason,
            "nudges": res.nudges,
            "implicit_calls": res.implicit_calls,
            "repeats": res.repeats,
            "ungrounded": res.ungrounded,
            "steps": [
                {
                    "tool": s.tool,
                    "args": s.arguments,
                    "ok": s.ok,
                    "observation": s.observation[:500],
                }
                for s in res.steps
            ],
        },
        ensure_ascii=False,
    )

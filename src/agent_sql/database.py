"""Accès aux données en lecture seule, avec garde-fous.

Le SQL vient d'un modèle de langage : on le traite comme une entrée non fiable.

1. **Analyse syntaxique** (sqlglot) : une seule instruction, et uniquement une requête
   de lecture (`SELECT`, `WITH ... SELECT`, `UNION`...). Tout le reste est refusé
   avant d'atteindre la base.
2. **Base isolée** : les tables sont chargées en mémoire, puis l'accès aux fichiers et
   au réseau est coupé et la configuration verrouillée. Même une requête qui passerait
   l'étape 1 ne peut ni lire un fichier local ni modifier la configuration.
3. **Limites** : nombre de lignes renvoyées plafonné, délai maximal par requête.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

import duckdb
import sqlglot
from sqlglot import exp

from agent_sql import catalog

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
READ_ONLY_ROOTS = (exp.Select, exp.Union, exp.Intersect, exp.Except)


class UnsafeQuery(ValueError):
    """Requête refusée par les garde-fous."""


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[tuple]
    truncated: bool

    def to_markdown(self, max_rows: int = 30) -> str:
        if not self.rows:
            return "(aucune ligne)"
        shown = self.rows[:max_rows]
        lines = ["| " + " | ".join(self.columns) + " |", "|" + "---|" * len(self.columns)]
        for row in shown:
            lines.append("| " + " | ".join(_fmt(v) for v in row) + " |")
        if len(self.rows) > max_rows or self.truncated:
            lines.append(f"... ({len(self.rows)}{'+' if self.truncated else ''} lignes au total)")
        return "\n".join(lines)


def _fmt(v) -> str:
    if isinstance(v, float):
        return f"{v:.4g}" if abs(v) < 1000 else f"{v:.0f}"
    return str(v)


def check_sql(sql: str) -> str:
    """Valide la requête et la renvoie nettoyée ; lève `UnsafeQuery` sinon."""
    try:
        statements = [s for s in sqlglot.parse(sql, read="duckdb") if s is not None]
    except sqlglot.errors.ParseError as exc:
        raise UnsafeQuery(f"SQL invalide : {str(exc).splitlines()[0]}") from exc
    if len(statements) != 1:
        raise UnsafeQuery("une seule instruction SQL est autorisée")
    root = statements[0]
    if not isinstance(root, READ_ONLY_ROOTS):
        raise UnsafeQuery(f"seules les requêtes de lecture sont autorisées (reçu : {root.key})")
    forbidden = (
        exp.Insert,
        exp.Update,
        exp.Delete,
        exp.Create,
        exp.Drop,
        exp.Alter,
        exp.Command,
        exp.Pragma,
        exp.Copy,
        exp.Set,
    )
    for node in root.walk():
        if isinstance(node, forbidden):
            raise UnsafeQuery(f"instruction interdite : {node.key}")
    return sql.strip().rstrip(";")


class Database:
    def __init__(self, data_dir: Path = DATA_DIR, max_rows: int = 200, timeout_s: float = 20):
        self.max_rows = max_rows
        self.timeout_s = timeout_s
        self.con = duckdb.connect(":memory:")
        for name in catalog.tables():
            path = (data_dir / f"{name}.parquet").as_posix()
            self.con.execute(f"CREATE TABLE {name} AS SELECT * FROM read_parquet('{path}')")
        self.con.execute("SET enable_external_access = false")
        self.con.execute("SET lock_configuration = true")

    def query(self, sql: str) -> QueryResult:
        sql = check_sql(sql)
        timer = threading.Timer(self.timeout_s, self.con.interrupt)
        timer.start()
        try:
            cur = self.con.execute(f"SELECT * FROM ({sql}) AS q LIMIT {self.max_rows + 1}")
            rows = cur.fetchall()
            columns = [d[0] for d in cur.description]
        except duckdb.InterruptException as exc:
            raise UnsafeQuery(f"requête interrompue après {self.timeout_s:.0f} s") from exc
        finally:
            timer.cancel()
        return QueryResult(columns, rows[: self.max_rows], len(rows) > self.max_rows)

    def columns(self, table: str) -> dict[str, str]:
        """Colonnes réelles d'une table (nom -> type), pour vérifier le contexte."""
        return dict(
            self.con.execute(
                "SELECT column_name, data_type FROM information_schema.columns "
                "WHERE table_name = ? ORDER BY ordinal_position",
                [table],
            ).fetchall()
        )

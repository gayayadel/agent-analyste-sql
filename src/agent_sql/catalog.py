"""Couche de contexte : fichiers Markdown que l'agent lit pour comprendre les données.

    contexte/
      index.md        point d'entrée, toujours injecté dans le prompt système
      glossaire.md    mots-clés de la question -> sens et SQL
      regles.md       conventions et pièges connus
      exemples.md     questions résolues avec leur requête validée
      tables/<t>.md   une fiche par table : grain, colonnes, unités, pièges, requêtes types

Le contexte est versionné à côté du code, relu par des humains et testé : chaque
requête SQL qu'il contient est exécutée par les tests (`tests/test_contexte.py`).
"""

from __future__ import annotations

import re
from pathlib import Path

CONTEXT_DIR = Path(__file__).resolve().parents[2] / "contexte"


def tables(context_dir: Path = CONTEXT_DIR) -> list[str]:
    return sorted(p.stem for p in (context_dir / "tables").glob("*.md"))


def list_files(context_dir: Path = CONTEXT_DIR) -> list[str]:
    return sorted(p.relative_to(context_dir).as_posix() for p in context_dir.rglob("*.md"))


def read(name: str, context_dir: Path = CONTEXT_DIR) -> str:
    """Lit un fichier de contexte. Refuse tout chemin qui sortirait du dossier."""
    name = name.strip().lstrip("/")
    if not name.endswith(".md"):
        name += ".md"
    if name.split("/")[0] in tables(context_dir) or name[:-3] in tables(context_dir):
        name = f"tables/{Path(name).name}"  # « stations » ou « stations.md » suffisent
    root = context_dir.resolve()
    path = (root / name).resolve()
    if root not in path.parents or not path.is_file():
        raise FileNotFoundError(
            f"fichier de contexte introuvable : {name}. Fichiers : {', '.join(list_files())}"
        )
    return path.read_text(encoding="utf-8")


def glossary_entries(context_dir: Path = CONTEXT_DIR) -> list[str]:
    text = read("glossaire.md", context_dir)
    return [
        m.group(0).strip()
        for m in re.finditer(r"^- \*\*.+?(?=^- \*\*|^#|\Z)", text, flags=re.M | re.S)
    ]


def _norm(s: str) -> str:
    import unicodedata

    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def search_glossary(term: str, context_dir: Path = CONTEXT_DIR) -> str:
    """Entrées du glossaire qui mentionnent le terme (sans tenir compte des accents)."""
    t = _norm(term)
    hits = [e for e in glossary_entries(context_dir) if t in _norm(e)]
    if hits:
        return "\n".join(hits)
    return (
        f"aucune entrée pour « {term} » dans le glossaire. Les noms de villes, de départements "
        "et de régions n'y figurent pas : filtre directement avec `ville ILIKE '...%'`, "
        "`nom_departement ILIKE '...'` ou `nom_region` (voir tables/stations.md et "
        "tables/departements.md). Pour une date, écris-la `DATE 'AAAA-MM-JJ'`."
    )


def sql_blocks(text: str) -> list[str]:
    return [m.strip() for m in re.findall(r"```sql\n(.*?)```", text, flags=re.S)]


# --------------------------------------------------------------------------- sélection
# Un petit modèle ne va pas toujours lire les bons fichiers de lui-même. Avant le
# premier appel, on sélectionne donc dans le contexte ce qui ressemble le plus à la
# question (recherche lexicale pondérée, sans dépendance) et on l'injecte dans le prompt.

STOPWORDS = set(
    "a au aux avec ce ces combien comment dans de des du elle en est et il ils la le les leur "
    "lui ma mais me meme mes moi mon ne nos notre nous on ou par pas pour qu que quel quelle "
    "quelles quels qui sa se ses son sur ta te tes toi ton tu un une vos votre vous y ete etait "
    "sont ont avait quoi plus moins tres entre depuis cette cet".split()
)


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", _norm(text))
    return [w.rstrip("s") if len(w) > 3 else w for w in words if w not in STOPWORDS]


def _glossary_keys(entry: str) -> list[str]:
    """Termes en gras et synonymes en italique, avant la traduction SQL (premier `)."""
    head = entry.split("`")[0]
    keys = re.findall(r"\*\*([^*]+)\*\*", head) + re.findall(r"(?<!\*)\*([^*]+)\*(?!\*)", head)
    return [_norm(k).strip() for k in keys if len(k.strip()) >= 2]


def relevant_glossary(question: str, context_dir: Path = CONTEXT_DIR) -> list[str]:
    q = f" {' '.join(re.findall(r'[a-z0-9]+', _norm(question)))} "
    hits = []
    for entry in glossary_entries(context_dir):
        for key in _glossary_keys(entry):
            for variant in re.split(r"\s*/\s*", key):
                k = " ".join(re.findall(r"[a-z0-9]+", variant))
                if k and f" {k} " in q:
                    hits.append(entry)
                    break
            else:
                continue
            break
    return hits


def _rank(question: str, docs: dict[str, str], k: int) -> list[str]:
    import math

    q = set(tokens(question))
    doc_tokens = {name: set(tokens(text)) for name, text in docs.items()}
    n = len(docs)
    df = {t: sum(t in d for d in doc_tokens.values()) for t in q}
    scores = {
        name: sum(math.log(1 + n / df[t]) for t in q if df[t] and t in toks)
        for name, toks in doc_tokens.items()
    }
    ranked = sorted(scores, key=lambda name: -scores[name])
    return [name for name in ranked[:k] if scores[name] > 0]


def example_sections(context_dir: Path = CONTEXT_DIR) -> dict[str, str]:
    text = read("exemples.md", context_dir)
    parts = re.split(r"^## ", text, flags=re.M)[1:]
    return {p.splitlines()[0].strip(): "## " + p.strip() for p in parts}


def relevant_context(
    question: str, n_tables: int = 2, n_examples: int = 2, context_dir: Path = CONTEXT_DIR
) -> str:
    """Bloc de contexte injecté avant le premier appel au modèle."""
    cards = {t: read(f"tables/{t}.md", context_dir) for t in tables(context_dir)}
    # on classe les tables sur leur en-tête (titre, grain, usage) : plus discriminant
    heads = {t: "\n".join(c.splitlines()[:5]) for t, c in cards.items()}
    examples = example_sections(context_dir)
    parts = []
    gloss = relevant_glossary(question, context_dir)
    if gloss:
        parts.append("### Glossaire (entrées liées à la question)\n" + "\n".join(gloss))
    for t in _rank(question, heads, n_tables):
        parts.append(f"### Fiche de la table {t}\n{cards[t]}")
    for title in _rank(question, {k: k for k in examples}, n_examples):
        parts.append(f"### Exemple proche\n{examples[title]}")
    return "\n\n".join(parts)

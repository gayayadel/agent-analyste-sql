"""Vérification d'ancrage : chaque chiffre de la réponse vient-il d'un résultat de requête ?

Un petit modèle peut « finir » une réponse avec un chiffre plausible mais inventé.
On extrait les nombres de la réponse (hors dates, années et nombres déjà présents dans
la question) et on vérifie qu'ils apparaissent, à l'arrondi près, dans les résultats
des requêtes exécutées. Un nombre calculé de tête par le modèle (une différence, une
moyenne) est donc signalé : c'est voulu, les calculs doivent être faits en SQL.
"""

from __future__ import annotations

import re

MONTHS = (
    "janvier|février|fevrier|mars|avril|mai|juin|juillet|août|aout|septembre|"
    "octobre|novembre|décembre|decembre"
)


def numbers_in(text: str) -> list[float]:
    """Nombres d'un texte français ou anglais : 1,556 / 1.556 / 15 106 / 15106 / -0,08."""
    text = text.replace("\u202f", " ").replace("\xa0", " ")
    # 1,679,035 (milliers au format anglais) : au moins deux groupes, sinon c'est une décimale
    text = re.sub(r"\d{1,3}(?:,\d{3}){2,}\b", lambda m: m.group(0).replace(",", ""), text)
    out = []
    for m in re.finditer(r"-?\d{1,3}(?:[ ]\d{3})+(?:[.,]\d+)?|-?\d+(?:[.,]\d+)?", text):
        out.append(float(m.group(0).replace(" ", "").replace(",", ".")))
    return out


def _without_dates(text: str) -> str:
    text = re.sub(r"```.*?```|`[^`]*`", " ", text, flags=re.S)
    text = re.sub(r"\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4}", " ", text)
    text = re.sub(rf"\b\d{{1,2}}(er)?\s+(?:{MONTHS})\b", " ", text, flags=re.I)
    text = re.sub(r"\b(19|20)\d{2}\b", " ", text)  # années
    return text


def ungrounded_numbers(answer: str, observations: list[str], question: str = "") -> list[float]:
    observed = [n for obs in observations for n in numbers_in(obs)]
    asked = set(numbers_in(_without_dates(question)))
    missing = []
    for n in numbers_in(_without_dates(answer)):
        if n in asked or abs(n) < 1e-9:
            continue
        tol = max(abs(n) * 0.006, 0.0015)
        # 0.442 affiché 44,2 % : seulement pour des proportions, sinon la tolérance
        # absorberait n'importe quel grand nombre
        candidates = observed + [o * 100 for o in observed if abs(o) <= 1.5]
        if not any(abs(abs(o) - abs(n)) <= tol for o in candidates):
            missing.append(n)
    return missing

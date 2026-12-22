"""Synthèse des évaluations : evals/resultats/*.jsonl -> reports/resultats.md + figure.

Fichiers attendus : `baseline_*.jsonl` (sans agent) et `vN_agent_*.jsonl` (versions
successives de l'agent ; `_partiel` = série interrompue, gardée pour l'historique).
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from agent_sql.evaluation import rescore  # noqa: E402

VERSIONS = {
    "v1": "Agent v1 : boucle simple",
    "v2": "Agent v2 : + relance si le modèle annonce sans agir, erreurs enrichies",
    "v3": "Agent v3 : + finalisation, requêtes répétées bloquées, SQL écrit en texte exécuté",
    "v4": "Agent v4 : + sélection automatique du contexte (glossaire, fiches, exemples)",
    "v5": "Agent v5 : + glossaire des notions absentes, jours de la semaine explicites",
}


def label(stem: str) -> str:
    if stem.startswith("baseline"):
        return "Sans agent : une seule génération de SQL"
    return VERSIONS.get(stem.split("_")[0], stem)


def pct(n: int, d: int) -> str:
    return f"{n}/{d} ({n / d:.0%})" if d else "—"


def main(
    results_dir: Path = Path("evals/resultats"),
    control_dir: Path = Path("evals/resultats_controle"),
    out: Path = Path("reports"),
) -> None:
    # renotation systématique : le barème ou les questions ont pu être corrigés depuis
    runs = {p.stem: rescore(p) for p in sorted(results_dir.glob("*.jsonl"))}
    complete = {n: rs for n, rs in runs.items() if "partiel" not in n}
    agents = sorted(n for n in runs if "_agent_" in n)
    final = max((n for n in complete if "_agent_" in n), default=None)
    baseline = next((n for n in complete if n.startswith("baseline")), None)
    out.mkdir(exist_ok=True)

    lines = [
        "# Résultats de l'évaluation",
        "",
        "30 questions en français notées automatiquement (`evals/questions.json`, "
        "`src/agent_sql/evaluation.py`). Modèle local `qwen2.5:7b`, température 0.",
        "",
        "## Système final contre référence sans agent",
        "",
        "| Système | Bonnes réponses | Réponses avec chiffre non sourcé | Temps moyen | "
        "Appels d'outils (moy.) |",
        "|---|---|---|---|---|",
    ]
    for name in (final, baseline):
        if not name:
            continue
        rs = runs[name]
        n_ok = sum(r["correct"] for r in rs)
        ungrounded = sum(1 for r in rs if r.get("ungrounded"))
        lines.append(
            f"| {label(name)} | **{pct(n_ok, len(rs))}** | "
            f"{ungrounded if '_agent_' in name else '—'} | "
            f"{sum(r['seconds'] for r in rs) / len(rs):.0f} s | "
            f"{sum(len(r['steps']) for r in rs) / len(rs):.1f} |"
        )

    # itérations : v1 et v2 ont été interrompues (séries partielles), d'où deux colonnes
    first12 = {f"q{i:02d}" for i in range(1, 13)}
    lines += [
        "",
        "## Itérations de l'agent",
        "",
        "Chaque version corrige un défaut observé dans les traces de la précédente. v1 et v2 "
        "ont été arrêtées en cours de série (v2 a été abandonnée car elle régressait).",
        "",
        "| Version | Questions q01-q12 | Série complète (30) |",
        "|---|---|---|",
    ]
    for n in agents:
        rs = runs[n]
        ok12 = sum(r["correct"] for r in rs if r["id"] in first12)
        full = pct(sum(r["correct"] for r in rs), len(rs)) if len(rs) == 30 else "interrompue"
        lines.append(f"| {label(n)} | {ok12}/12 | {full} |")

    cats = sorted({r["categorie"] for rs in complete.values() for r in rs})
    shown = [n for n in (final, baseline) if n]
    by_cat: dict[str, dict[str, float]] = defaultdict(dict)
    for n in shown:
        for c in cats:
            sub = [r for r in runs[n] if r["categorie"] == c]
            by_cat[c][n] = sum(r["correct"] for r in sub) / len(sub) if sub else 0
    lines += [
        "",
        "## Par catégorie",
        "",
        "| Catégorie | " + " | ".join(label(n).split(" :")[0] for n in shown) + " |",
        "|---|" + "---|" * len(shown),
    ]
    for c in cats:
        lines.append(f"| {c} | " + " | ".join(f"{by_cat[c][n]:.0%}" for n in shown) + " |")

    control = {p.stem: rescore(p) for p in sorted(control_dir.glob("*.jsonl"))}
    if control:
        lines += [
            "",
            "## Jeu de contrôle (10 questions jamais utilisées pour régler l'agent)",
            "",
            "Les versions v2 à v5 ont été corrigées en regardant les échecs sur les 30 questions "
            "principales, ce qui peut surestimer leur score. Ce second jeu, écrit avant d'être "
            "lancé une seule fois, mesure ce qui se généralise.",
            "",
            "| Système | Bonnes réponses | Réponses avec chiffre non sourcé |",
            "|---|---|---|",
        ]
        for name, rs in sorted(control.items(), key=lambda kv: kv[0].startswith("baseline")):
            n_ok = sum(r["correct"] for r in rs)
            ungrounded = sum(1 for r in rs if r.get("ungrounded"))
            lines.append(
                f"| {label(name)} | **{pct(n_ok, len(rs))}** | "
                f"{ungrounded if '_agent_' in name else '—'} |"
            )

    fails = [r for r in runs.get(final, []) if not r["correct"]]
    if fails:
        lines += [
            "",
            "## Échecs du système final",
            "",
            "| Question | Verdict | Réponse (début) |",
            "|---|---|---|",
        ]
        for r in fails:
            ans = (r["answer"] or "").split("```")[0].replace("\n", " ").replace("|", "/")[:140]
            lines.append(f"| {r['id']} — {r['question']} | {r['verdict']} | {ans} |")
    (out / "resultats.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    fig, ax = plt.subplots(figsize=(9, 4))
    width = 0.8 / max(len(shown), 1)
    colors = ["#4C78A8", "#B0B0B0"]
    for i, n in enumerate(shown):
        ax.bar(
            [j + i * width for j in range(len(cats))],
            [by_cat[c][n] for c in cats],
            width=width,
            label=label(n).split(" :")[0],
            color=colors[i % 2],
        )
    ax.set_xticks(
        [j + width * (len(shown) - 1) / 2 for j in range(len(cats))], cats, rotation=30, ha="right"
    )
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_ylabel("bonnes réponses")
    ax.set_title("Taux de bonnes réponses par catégorie de question")
    ax.set_ylim(0, 1.22)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.legend(loc="upper center", ncol=2, frameon=False)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "precision_par_categorie.png", dpi=120)
    print(out / "resultats.md")


if __name__ == "__main__":
    main()

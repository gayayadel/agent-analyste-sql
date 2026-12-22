"""Pose une question à l'agent et affiche son raisonnement outil par outil.

agent-sql "Combien coûte le diesel à Lyon en ce moment ?"
agent-sql --model qwen2.5:7b --host http://127.0.0.1:11434 "..."
"""

from __future__ import annotations

import argparse

from agent_sql.agent import Agent, OllamaLLM


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("question")
    parser.add_argument("--model", default="qwen2.5:7b")
    parser.add_argument("--host", default=None)
    args = parser.parse_args()
    res = Agent(OllamaLLM(args.model, args.host)).ask(args.question)
    for i, s in enumerate(res.steps, 1):
        arg = next(iter(s.arguments.values()), "") if s.arguments else ""
        print(f"[{i}] {s.tool}({str(arg)[:120]!r}) -> {'ok' if s.ok else 'ERREUR'}")
        if s.tool == "executer_sql" or not s.ok:
            print("    " + s.observation[:400].replace("\n", "\n    "))
    print(f"\n{res.answer}\n\n({res.seconds:.0f} s, {len(res.steps)} appels d'outils)")


if __name__ == "__main__":
    main()

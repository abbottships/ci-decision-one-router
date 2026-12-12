#!/usr/bin/env python3
"""Held-out scoring: tune a threshold per workflow on even PR numbers, test on odd ones.

    python3 eval/score.py gemini-decision-1 gemini-decision-1-signals --max-loss 0.02

A workflow's threshold is the highest one that loses at most --max-loss of useful runs on the train half;
with none, it always runs. Writes eval/results/<run>-thresholds.json for each run.
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from replay import label  # noqa: E402
from router.config import load  # noqa: E402

TS = [0.02, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8]
HERE = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--data", default=str(HERE / "data/gh-aw.jsonl"))
    ap.add_argument("--config", default=str(HERE / "gh-aw-eval.yml"), help="any config listing the workflows")
    ap.add_argument("--results", default=str(HERE / "results"))
    ap.add_argument("--max-loss", type=float, default=0.02)
    a = ap.parse_args()
    cfg = load(a.config)
    rows = list({r["number"]: r for r in map(json.loads, Path(a.data).read_text().splitlines())}.values())
    L = {(r["number"], w.name): label(r, w) for r in rows for w in cfg.workflows}
    train = [r for r in rows if r["number"] % 2 == 0]
    test = [r for r in rows if r["number"] % 2 == 1]

    for run in a.runs:
        D = {j["number"]: j for j in map(json.loads, (Path(a.results) / f"{run}-decisions.jsonl").read_text().splitlines())}

        def stats(wf, t, subset):
            c = collections.Counter()
            for r in subset:
                lab = L[(r["number"], wf)]
                if not lab["ran"] or r["number"] not in D:
                    continue
                p = D[r["number"]]["workflows"][wf]["p"]
                go = p is None or p >= t
                c["ran"] += 1
                c["mins"] += lab["agent_secs"] / 60
                c["useful"] += lab["useful"]
                if not go:
                    c["skip"] += 1
                    c["saved"] += lab["agent_secs"] / 60
                    c["lost"] += lab["useful"]
                    c["noact"] += lab["outcome"] == "no_action"
            return c

        print(f"\n## {run} (tuned on {len(train)} even PRs, tested on {len(test)} odd PRs)\n")
        print("| workflow | threshold | runs skipped | no-action skipped | useful lost | agent min saved |")
        print("|---|---|---|---|---|---|")
        tot, chosen = collections.Counter(), {}
        for wf in cfg.workflows:
            best = None
            for t in TS:
                c = stats(wf.name, t, train)
                if c["ran"] and c["lost"] <= a.max_loss * max(c["useful"], 1) and c["skip"] > 0 and (best is None or c["skip"] > best[1]["skip"]):
                    best = (t, c)
            t = best[0] if best else None
            c = stats(wf.name, t if t is not None else -1, test)
            tot += c
            if t is not None:
                chosen[wf.name] = t
            pct = f"{c['skip']} of {c['ran']} ({c['skip'] / c['ran']:.0%})" if c["ran"] else "-"
            print(f"| {wf.name} | {t if t is not None else 'always run'} | {pct} | {c['noact']} | {c['lost']} of {c['useful']} | {c['saved']:.0f} of {c['mins']:.0f} |")
        print(f"| **all** | | {tot['skip']} of {tot['ran']} ({tot['skip'] / tot['ran']:.0%}) | {tot['noact']} | "
              f"{tot['lost']} of {tot['useful']} ({tot['lost'] / max(tot['useful'], 1):.1%}) | {tot['saved']:.0f} of {tot['mins']:.0f} ({tot['saved'] / tot['mins']:.0%}) |")
        (Path(a.results) / f"{run}-thresholds.json").write_text(json.dumps(chosen, indent=1) + "\n")


if __name__ == "__main__":
    main()

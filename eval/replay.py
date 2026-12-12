#!/usr/bin/env python3
"""Replays collected PRs through the router and compares it with what actually ran.

    GEMINI_API_KEY=... python3 eval/replay.py --data eval/data/gh-aw.jsonl --config examples/gh-aw-router.yml

For each PR and each agentic workflow in the config:
  ran      the workflow's agent job actually ran (gh-aw's own triggers and gates let it through)
  useful   a bot comment or review links back to one of that workflow's runs on the PR (it said something)
  router   what the router would have decided

Writes eval/results/<name>-decisions.jsonl (resumable, so rate limits only slow it down) and prints a summary.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from router.client import DecisionsClient  # noqa: E402
from router.config import load  # noqa: E402
from router.decide import decide  # noqa: E402
from router.pr import FileChange, PullRequest  # noqa: E402

PRICE_PER_M = 0.10


def workflow_file(wf) -> str:
    return wf.file or f"{wf.name}.lock.yml"


def _secs(job) -> float:
    try:
        a = datetime.fromisoformat(job["started_at"].replace("Z", "+00:00"))
        b = datetime.fromisoformat(job["completed_at"].replace("Z", "+00:00"))
        return max((b - a).total_seconds(), 0.0)
    except (KeyError, TypeError, AttributeError, ValueError):
        return 0.0


OUTCOME = re.compile(r"\*\*Outcome:\*\* `(\w+)`")
NO_ACTION = re.compile(r"no action needed|lean already|no (blocking |actionable )?findings|found no actionable|no\\?_findings|no applicable|is aligned|already merged|"
                       r"no specification (update|edit)|no actionable|found no|nothing to (review|flag)|no issues", re.I)
ACTION = re.compile(r"request\\?_changes|inline finding|\d+ (inline )?findings|one (inline |non-blocking )?finding|"
                    r"synchroni[sz]ed|commit queued|adr required|review \(comment|overall review|overall comment review|"
                    r"queued for pr|test quality score|published", re.I)


def classify(comment: dict) -> str | None:
    """action | no_action | incomplete | completed | None for one bot comment or review.

    gh-aw posts a completion comment per run. When the agent called noop it carries an "Agent messages"
    section saying why; when it produced outputs (a review, inline comments) the section is absent,
    so a bare completion counts as a weaker "completed" signal.
    """
    head, text = comment.get("head", ""), comment.get("head", "") + comment.get("tail", "")
    if "Agent messages" in text:
        msg = text.split("Agent messages", 1)[1][:400]
        if "Incomplete work" in msg[:200]:
            return "incomplete"
        m = OUTCOME.search(text)
        if m and m.group(1) in ("reported_no_action", "reported_action"):
            return "action" if m.group(1) == "reported_action" else "no_action"
        if re.search(r"request\\?_changes|\d+ inline findings|one (inline |non-blocking )?(correctness )?finding", msg, re.I):
            return "action"
        if NO_ACTION.search(msg):
            return "no_action"
        return "action" if ACTION.search(msg) else None
    if comment.get("kind") in ("review", "review_comment"):
        if NO_ACTION.search(head):
            return "no_action"
        return "action" if head.strip() else None
    if re.search(r"Test Quality Sentinel Report|ADR Requir", head):
        return "action"
    if re.search(r"failed|is reviewing|is analy[sz]ing|has started|Comment Memory", head[:200]):
        return None
    if re.search(r"completed", head[:200]):
        return "completed"
    return None


def label(row: dict, wf) -> dict:
    """What happened to one workflow on one PR.

    outcome: action (it said something worth reading), no_action (it ran and found nothing),
    incomplete (it broke), or unknown. A PR counts as action if any of its runs acted.
    """
    runs = [r for r in row.get("runs") or [] if (r.get("path") or "").endswith("/" + workflow_file(wf))]
    agent_runs = [r for r in runs if any(j["name"] == "agent" and j.get("conclusion") not in (None, "skipped")
                                         for j in r.get("jobs") or [])]
    ids = {str(r["id"]) for r in runs}
    seen = set()
    for c in row.get("comments") or []:
        text = c.get("head", "") + c.get("tail", "")
        if any(f"/actions/runs/{i}" in text or f"id: {i}" in text for i in ids) or f"workflow_id: {wf.name}," in text:
            if (k := classify(c)) is not None:
                seen.add(k)
    order = ("action", "no_action", "completed", "incomplete")
    outcome = next((k for k in order if k in seen), "unknown" if agent_runs else "not_run")
    if outcome == "completed":
        outcome = "action"
    secs = sum(_secs(j) for r in agent_runs for j in r.get("jobs") or [] if j["name"] == "agent")
    return {"triggered": bool(runs), "ran": bool(agent_runs), "outcome": outcome,
            "useful": outcome == "action", "agent_secs": secs}


def to_pr(row: dict) -> PullRequest:
    return PullRequest(number=row["number"], title=row.get("title", ""), body=row.get("body", ""),
                       author_association=row.get("author_association") or "NONE", is_fork=row.get("is_fork", False),
                       is_draft=bool(row.get("draft")), labels=row.get("labels") or [],
                       files=[FileChange(f["path"], f.get("status") or "modified", f.get("additions", 0),
                                         f.get("deletions", 0), f.get("patch") or "") for f in row.get("files") or []],
                       head_sha=row.get("head_sha", ""), head_ref=row.get("head_ref", ""))


def run_router(cfg, rows, out: Path, client, pause_s: float):
    done = {json.loads(l)["number"] for l in out.read_text().splitlines()} if out.exists() else set()
    with out.open("a") as f:
        for row in rows:
            if row["number"] in done:
                continue
            for attempt in range(6):
                r = decide(cfg, to_pr(row), client)
                if not (r.error and "429" in r.error):
                    break
                print(f"#{row['number']}: rate limited, waiting 30s", file=sys.stderr)
                time.sleep(30)
            f.write(json.dumps({"number": row["number"], **r.to_json()}) + "\n")
            f.flush()
            print(f"#{row['number']}: {r.model_ms} ms, {r.input_tokens} tokens, error={r.error}", file=sys.stderr)
            time.sleep(pause_s)


def report(cfg, rows, decisions: dict) -> str:
    names = [wf.name for wf in cfg.workflows if not wf.never_skip]
    lines = ["| workflow | PRs | ran today | useful | router runs | useful kept | useful missed | agent min saved |",
             "|---|---|---|---|---|---|---|---|"]
    tot = {"ran": 0, "useful": 0, "router": 0, "kept": 0, "missed": 0, "saved": 0.0, "n": 0}
    misses = []
    for name in names:
        wf = cfg.workflow(name)
        c = {"n": 0, "ran": 0, "useful": 0, "router": 0, "kept": 0, "missed": 0, "saved": 0.0}
        for row in rows:
            d = decisions.get(row["number"])
            if d is None or row.get("is_fork"):
                continue
            lab = label(row, wf)
            run = d["workflows"][name]["run"]
            c["n"] += 1
            c["ran"] += lab["ran"]
            c["useful"] += lab["useful"]
            c["router"] += run
            c["kept"] += lab["useful"] and run
            c["missed"] += lab["useful"] and not run
            if lab["ran"] and not run:
                c["saved"] += lab["agent_secs"] / 60
            if lab["useful"] and not run:
                misses.append(f"#{row['number']} {name} p={d['workflows'][name].get('p')}: {row.get('title', '')[:70]}")
        lines.append(f"| {name} | {c['n']} | {c['ran']} | {c['useful']} | {c['router']} | {c['kept']} | {c['missed']} | {c['saved']:.0f} |")
        for k in tot:
            tot[k] += c[k] if k != "router" else c["router"]
    lines.append(f"| **all** | {tot['n']} | {tot['ran']} | {tot['useful']} | {tot['router']} | {tot['kept']} | {tot['missed']} | {tot['saved']:.0f} |")
    ms = [d["model_ms"] for d in decisions.values() if d.get("model_ms")]
    toks = [d["input_tokens"] for d in decisions.values() if d.get("input_tokens")]
    errs = sum(1 for d in decisions.values() if d.get("error"))
    inj = sorted(((d.get("injection_risk") or 0), n) for n, d in decisions.items())[-3:]
    lines += ["",
              f"Router calls: {len(decisions)}, errors (failed open): {errs}",
              f"Latency p50 {statistics.median(ms):.0f} ms, p95 {sorted(ms)[int(len(ms) * .95) - 1]:.0f} ms" if ms else "",
              f"Input tokens p50 {statistics.median(toks):.0f}; cost per PR at ${PRICE_PER_M}/M: ${statistics.mean(toks) * PRICE_PER_M / 1e6:.5f}" if toks else "",
              f"Highest injection scores: {', '.join(f'#{n} {p:.2f}' for p, n in inj)}",
              "", "Useful runs the router would have skipped:", *(misses or ["none"])]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="eval/data/gh-aw.jsonl")
    ap.add_argument("--config", default="examples/gh-aw-router.yml")
    ap.add_argument("--name", default="gemini")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--pause", type=float, default=0.0, help="seconds between calls (free tier: ~20)")
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--out-dir", default=str(Path(__file__).resolve().parent / "results"))
    a = ap.parse_args()
    cfg = load(a.config)
    cfg.untrusted_authors = "route"      # we want the model's view on every PR, forks are excluded in the report
    rows = list({r["number"]: r for r in map(json.loads, Path(a.data).read_text().splitlines())}.values())
    rows = rows[: a.limit] if a.limit else rows
    out = Path(a.out_dir) / f"{a.name}-decisions.jsonl"
    out.parent.mkdir(exist_ok=True)
    if not a.report_only:
        key = os.environ.get("ROUTER_API_KEY") or os.environ.get("GEMINI_API_KEY")
        run_router(cfg, rows, out, DecisionsClient(cfg.provider, cfg.model, key, cfg.url, 30), a.pause)
    decisions = {json.loads(l)["number"]: json.loads(l) for l in out.read_text().splitlines()}
    text = report(cfg, rows, decisions)
    (out.parent / f"{a.name}-summary.md").write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()

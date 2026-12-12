#!/usr/bin/env python3
"""Live replay: run the router and the master reviewer on Actions for merged github/gh-aw PRs, then compare
with what gh-aw's own reviewers actually did on the same head commit.

    python3 eval/live_replay.py pick --data eval/data/gh-aw.jsonl -n 10          > eval/live/picked.json
    python3 eval/live_replay.py dispatch --repo OWNER/NAME eval/live/picked.json
    python3 eval/live_replay.py measure  --repo OWNER/NAME --data eval/data/gh-aw.jsonl eval/live/picked.json

Uses the `gh` CLI. Real-run cost counts only runs on the PR's final head SHA, since the replay reviews that commit once.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import re
import subprocess
import sys
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from replay import _secs, label  # noqa: E402
from router.config import load  # noqa: E402

CONFIG = ".github/router-replay.yml"
REPLAY_WF = "replay.yml"
MASTER_WF = "gh-aw-master-reviewer.lock.yml"
VERDICT = re.compile(r"<!--\s*verdict:([\w-]+)=(findings|no_findings)\s*-->")


def gh(*args: str, raw: bool = False):
    out = subprocess.run(["gh", "api", *args], check=True, capture_output=True).stdout
    return out if raw else (json.loads(out) if out.strip() else None)


def rows(path: str) -> dict[int, dict]:
    seen = {}
    with open(path) as f:
        for line in f:
            r = json.loads(line)
            seen[r["number"]] = r
    return seen


def pick(args) -> None:
    """Held-out (odd) PRs whose reviewers ran on the final head, half where a gated reviewer was useful on the final head, half where none was."""
    cfg = load(args.config)
    useful, quiet = [], []
    for n, r in sorted(rows(args.data).items()):
        if n % 2 == 0 or not r.get("files"):
            continue
        labels = {wf.name: label(r, wf) for wf in cfg.workflows}
        if not any(v["ran"] for v in labels.values()) or _real(r, cfg)["jobs"] < 5:
            continue  # the reviewers must have run on the final head, which is the commit the replay reviews
        (useful if any(v["useful"] for k, v in labels.items() if k != "mattpocock-skills-reviewer") else quiet).append(n)
    step = lambda xs, k: xs[:: max(1, len(xs) // k)][:k]
    chosen = sorted(step(useful, args.n - args.n // 2) + step(quiet, args.n // 2))
    json.dump({"prs": chosen}, sys.stdout, indent=1)
    print()


def dispatch(args) -> None:
    for n in json.load(open(args.picked))["prs"]:
        gh("-X", "POST", f"repos/{args.repo}/actions/workflows/{REPLAY_WF}/dispatches",
           "-f", f"ref={args.ref}", "-f", f"inputs[pr_number]={n}")
        print(f"dispatched replay of gh-aw#{n}", flush=True)
        time.sleep(args.gap)


def _runs(repo: str, wf: str) -> list[dict]:
    out, page = [], 1
    while True:
        batch = gh(f"repos/{repo}/actions/workflows/{wf}/runs?per_page=100&page={page}")["workflow_runs"]
        out += batch
        if len(batch) < 100:
            return out
        page += 1


def _jobs(repo: str, run_id: int) -> list[dict]:
    return gh(f"repos/{repo}/actions/runs/{run_id}/jobs?per_page=100")["jobs"]


def _cost(jobs: list[dict]) -> dict:
    secs = [_secs(j) for j in jobs if j.get("conclusion") not in (None, "skipped")]
    agent = sum(_secs(j) for j in jobs if j["name"] == "agent")
    return {"jobs": len(secs), "job_min": sum(secs) / 60, "billable_min": sum(math.ceil(s / 60) for s in secs if s > 0),
            "agent_min": agent / 60}


def _artifact(repo: str, run_id: int, name: str, member_suffix: str) -> str | None:
    for a in gh(f"repos/{repo}/actions/runs/{run_id}/artifacts")["artifacts"]:
        if a["name"] == name:
            z = zipfile.ZipFile(io.BytesIO(gh(f"repos/{repo}/actions/artifacts/{a['id']}/zip", raw=True)))
            for m in z.namelist():
                if m.endswith(member_suffix):
                    return z.read(m).decode()
    return None


def _master_output(repo: str, run_id: int) -> str:
    """The staged comment body, wherever this gh-aw version keeps the agent output."""
    for name in ("agent", "agent-output", "agent_outputs", "safe-output", "safe-outputs-items"):
        for suffix in ("agent_output.json", "safeoutputs.jsonl", "output.jsonl"):
            try:
                text = _artifact(repo, run_id, name, suffix)
            except subprocess.CalledProcessError:
                text = None
            if text:
                return text
    return ""


def _real(row: dict, cfg) -> dict:
    head = row["head_sha"]
    out = {"workflows": {}, "job_min": 0.0, "billable_min": 0, "agent_min": 0.0, "jobs": 0}
    names = {wf.name: wf for wf in cfg.workflows}
    for r in row.get("runs") or []:
        name = (r.get("path") or "").rsplit("/", 1)[-1].removesuffix(".lock.yml")
        if name not in names or r.get("head_sha") != head:
            continue
        c = _cost(r.get("jobs") or [])
        for k in ("job_min", "billable_min", "agent_min", "jobs"):
            out[k] += c[k]
    for name, wf in names.items():
        lb = label(row, wf)
        out["workflows"][name] = {"ran": lb["ran"], "useful": lb["useful"], "outcome": lb["outcome"]}
    return out


def measure(args) -> None:
    cfg = load(args.config)
    data = rows(args.data)
    picked = json.load(open(args.picked))["prs"]
    title = re.compile(r"gh-aw#(\d+)")
    route_runs = {int(m.group(1)): r for r in _runs(args.repo, REPLAY_WF) if (m := title.search(r.get("display_title", "")))}
    master_runs = {int(m.group(1)): r for r in _runs(args.repo, MASTER_WF) if (m := title.search(r.get("display_title", "")))}
    results = []
    for n in picked:
        row, rr, mr = data[n], route_runs.get(n), master_runs.get(n)
        rec = {"pr": n, "real": _real(row, cfg), "router": None, "route_cost": None, "master_cost": None, "verdicts": {}}
        if rr:
            rec["route_cost"] = _cost(_jobs(args.repo, rr["id"]))
            log = _artifact(args.repo, rr["id"], "router-decisions", "router-decisions.jsonl")
            rec["router"] = json.loads(log.splitlines()[-1]) if log else None
        if mr:
            rec["master_cost"] = _cost(_jobs(args.repo, mr["id"]))
            rec["master_conclusion"] = mr.get("conclusion")
            rec["verdicts"] = dict(VERDICT.findall(_master_output(args.repo, mr["id"]).replace("\\n", "\n")))
        results.append(rec)
    Path(args.out).write_text(json.dumps(results, indent=1))
    print(report(results))


def report(results: list[dict]) -> str:
    lines = ["| PR | real jobs | real min (billable) | router path jobs | router path min (billable) | reviewers chosen | real useful | master found |",
             "|---|---|---|---|---|---|---|---|"]
    tot = {"rj": 0, "rm": 0.0, "rb": 0, "lj": 0, "lm": 0.0, "lb": 0}
    agree = disagree_missed = 0
    for r in results:
        real = r["real"]
        route = r["route_cost"] or {"jobs": 0, "job_min": 0, "billable_min": 0}
        master = r["master_cost"] or {"jobs": 0, "job_min": 0, "billable_min": 0}
        lj, lm, lb = route["jobs"] + master["jobs"], route["job_min"] + master["job_min"], route["billable_min"] + master["billable_min"]
        chosen = [k for k, v in ((r["router"] or {}).get("workflows") or {}).items() if v.get("run")]
        useful = [k for k, v in real["workflows"].items() if v["useful"]]
        found = [k for k, v in r["verdicts"].items() if v == "findings"]
        for k in useful:
            if k in found:
                agree += 1
            elif k not in chosen:
                disagree_missed += 1
        tot["rj"] += real["jobs"]; tot["rm"] += real["job_min"]; tot["rb"] += real["billable_min"]
        tot["lj"] += lj; tot["lm"] += lm; tot["lb"] += lb
        lines.append(f"| #{r['pr']} | {real['jobs']} | {real['job_min']:.1f} ({real['billable_min']}) | {lj} | {lm:.1f} ({lb}) | "
                     f"{', '.join(chosen) or 'none'} | {', '.join(useful) or 'none'} | {', '.join(found) or 'none'} |")
    lines.append(f"| **total** | {tot['rj']} | {tot['rm']:.1f} ({tot['rb']}) | {tot['lj']} | {tot['lm']:.1f} ({tot['lb']}) | | | |")
    lines.append("")
    lines.append(f"Real useful reviews also found by the master run: {agree}. Real useful reviews the router skipped: {disagree_missed}.")
    return "\n".join(lines)


def main() -> None:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("pick"); a.add_argument("--data", required=True); a.add_argument("-n", type=int, default=10)
    a.add_argument("--config", default=CONFIG)
    b = sub.add_parser("dispatch"); b.add_argument("--repo", required=True); b.add_argument("--ref", default="main")
    b.add_argument("--gap", type=float, default=20); b.add_argument("picked")
    c = sub.add_parser("measure"); c.add_argument("--repo", required=True); c.add_argument("--data", required=True)
    c.add_argument("--config", default=CONFIG); c.add_argument("--out", default="eval/live/measured.json"); c.add_argument("picked")
    args = p.parse_args()
    {"pick": pick, "dispatch": dispatch, "measure": measure}[args.cmd](args)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Collects merged PRs from a repo, with their diffs and what each PR-triggered workflow actually did.

Needs the GitHub CLI, signed in (any account: the data is public). Read-only.

    python3 eval/collect.py --repo github/gh-aw --prs 300 --out eval/data/gh-aw.jsonl

One line per PR: metadata, files with patches, and every pull_request workflow run on the PR's
branch with its jobs (name, conclusion). Labelling (did the workflow produce real output?) happens
later in label.py, so the raw data can be re-labelled without calling the API again.
Resumable: PRs already in --out are skipped.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path


def gh(path: str):
    for attempt in range(4):
        p = subprocess.run(["gh", "api", "-H", "Accept: application/vnd.github+json", path],
                           capture_output=True, text=True)
        if p.returncode == 0:
            return json.loads(p.stdout or "null")
        if "rate limit" in p.stderr.lower():
            print("rate limited, sleeping 60s", file=sys.stderr)
            time.sleep(60)
            continue
        if attempt == 3:
            raise RuntimeError(f"gh api {path}: {p.stderr.strip()[:300]}")
        time.sleep(2 ** attempt)


def merged_prs(repo: str, want: int):
    page = 1
    while want > 0:
        batch = gh(f"repos/{repo}/pulls?state=closed&sort=updated&direction=desc&per_page=100&page={page}") or []
        if not batch:
            return
        for p in batch:
            if p.get("merged_at") and want > 0:
                want -= 1
                yield p
        page += 1


def files(repo: str, n: int):
    out, page = [], 1
    while page <= 30:
        batch = gh(f"repos/{repo}/pulls/{n}/files?per_page=100&page={page}") or []
        out += [{"path": f["filename"], "status": f.get("status"), "additions": f.get("additions", 0),
                 "deletions": f.get("deletions", 0), "patch": f.get("patch") or ""} for f in batch]
        if len(batch) < 100:
            return out
        page += 1
    return out


def runs(repo: str, branch: str, created_after: str):
    out, page = [], 1
    while page <= 5:
        data = gh(f"repos/{repo}/actions/runs?branch={branch}&per_page=100&page={page}") or {}
        batch = data.get("workflow_runs") or []
        for r in batch:
            if r.get("event") not in ("pull_request", "pull_request_target") or r["created_at"] < created_after:
                continue
            # Jobs only for agentic workflows (compiled .lock.yml): those are the ones we label.
            jobs = (gh(f"repos/{repo}/actions/runs/{r['id']}/jobs?per_page=100") or {}) if (r.get("path") or "").endswith(".lock.yml") else {}
            out.append({"id": r["id"], "name": r.get("name"), "path": r.get("path"), "event": r.get("event"),
                        "head_sha": r.get("head_sha"), "conclusion": r.get("conclusion"),
                        "created_at": r["created_at"], "updated_at": r.get("updated_at"),
                        "jobs": [{"name": j["name"], "conclusion": j.get("conclusion"),
                                  "started_at": j.get("started_at"), "completed_at": j.get("completed_at")}
                                 for j in jobs.get("jobs") or []]})
        if len(batch) < 100:
            return out
        page += 1
    return out


def comments(repo: str, n: int):
    """Bot-written comments and reviews on the PR: gh-aw footers name the workflow that wrote them."""
    out = []
    for kind, path in (("issue_comment", f"repos/{repo}/issues/{n}/comments?per_page=100"),
                       ("review", f"repos/{repo}/pulls/{n}/reviews?per_page=100"),
                       ("review_comment", f"repos/{repo}/pulls/{n}/comments?per_page=100")):
        for c in gh(path) or []:
            user = c.get("user") or {}
            if user.get("type") != "Bot" and not user.get("login", "").endswith("[bot]"):
                continue
            body = c.get("body") or ""
            out.append({"kind": kind, "user": user.get("login"), "state": c.get("state"),
                        "created_at": c.get("created_at") or c.get("submitted_at"),
                        "len": len(body), "head": body[:300], "tail": body[-600:]})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="github/gh-aw")
    ap.add_argument("--prs", type=int, default=300)
    ap.add_argument("--out", default="eval/data/gh-aw.jsonl")
    a = ap.parse_args()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    # Rows from before comments were collected are redone.
    rows = [json.loads(l) for l in out.read_text().splitlines()] if out.exists() else []
    keep = [r for r in rows if "comments" in r]
    if len(keep) != len(rows):
        out.write_text("".join(json.dumps(r) + "\n" for r in keep))
    seen = {r["number"] for r in keep}
    with out.open("a") as f:
        for i, p in enumerate(merged_prs(a.repo, a.prs)):
            if p["number"] in seen:
                continue
            head = p.get("head") or {}
            row = {"number": p["number"], "title": p.get("title") or "", "body": p.get("body") or "",
                   "author_association": p.get("author_association"), "draft": p.get("draft"),
                   "is_fork": (head.get("repo") or {}).get("full_name") != a.repo,
                   "labels": [lb["name"] for lb in p.get("labels") or []],
                   "head_ref": head.get("ref"), "head_sha": head.get("sha"),
                   "created_at": p["created_at"], "merged_at": p["merged_at"],
                   "files": files(a.repo, p["number"]),
                   "runs": runs(a.repo, head.get("ref", ""), p["created_at"]),
                   "comments": comments(a.repo, p["number"])}
            f.write(json.dumps(row) + "\n")
            f.flush()
            print(f"{i + 1}: #{p['number']} files={len(row['files'])} runs={len(row['runs'])} comments={len(row['comments'])}", file=sys.stderr)


if __name__ == "__main__":
    main()

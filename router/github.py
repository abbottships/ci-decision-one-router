"""The GitHub side: read the PR, dispatch chosen workflows, post a check for each skipped one."""
from __future__ import annotations

import json
import os
import urllib.request

from .pr import FileChange, PullRequest

API = os.environ.get("GITHUB_API_URL", "https://api.github.com")


class GitHub:
    def __init__(self, token: str, repo: str, api: str = API):
        self.token, self.repo, self.api = token, repo, api.rstrip("/")

    def _call(self, method: str, path: str, body: dict | None = None):
        req = urllib.request.Request(
            f"{self.api}/repos/{self.repo}{path}", method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"authorization": f"Bearer {self.token}", "accept": "application/vnd.github+json",
                     "x-github-api-version": "2022-11-28", "content-type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
        return json.loads(raw) if raw else None

    def files(self, number: int, limit: int = 3000) -> list[FileChange]:
        out, page = [], 1
        while len(out) < limit:
            batch = self._call("GET", f"/pulls/{number}/files?per_page=100&page={page}") or []
            out += [FileChange(f["filename"], f.get("status", "modified"), f.get("additions", 0),
                               f.get("deletions", 0), f.get("patch") or "") for f in batch]
            if len(batch) < 100:
                break
            page += 1
        return out

    def pull(self, number: int) -> dict:
        return self._call("GET", f"/pulls/{number}")

    def dispatch(self, workflow_file: str, ref: str, inputs: dict[str, str]) -> None:
        self._call("POST", f"/actions/workflows/{workflow_file}/dispatches", {"ref": ref, "inputs": inputs})

    def skipped_check(self, name: str, sha: str, summary: str) -> None:
        # A "skipped" conclusion satisfies a required status check.
        self._call("POST", "/check-runs", {
            "name": name, "head_sha": sha, "status": "completed", "conclusion": "skipped",
            "output": {"title": "Not needed for this change", "summary": summary[:60000]}})


def pr_from_event(event: dict, gh: GitHub | None) -> PullRequest:
    p = event["pull_request"]
    head_repo = (p.get("head") or {}).get("repo") or {}
    base_repo = (p.get("base") or {}).get("repo") or {}
    pr = PullRequest(
        number=p["number"], title=p.get("title") or "", body=p.get("body") or "",
        author_association=p.get("author_association") or "NONE",
        is_fork=bool(head_repo.get("full_name") and head_repo.get("full_name") != base_repo.get("full_name")),
        is_draft=bool(p.get("draft")), labels=[lb["name"] for lb in p.get("labels") or []],
        head_sha=(p.get("head") or {}).get("sha", ""), head_ref=(p.get("head") or {}).get("ref", ""))
    if gh is not None:
        pr.files = gh.files(pr.number)
    return pr

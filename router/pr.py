"""What the router knows about a pull request, and the text the model reads."""
from __future__ import annotations

from dataclasses import dataclass, field

from .globs import any_match

TRUSTED_ASSOCIATIONS = {"OWNER", "MEMBER", "COLLABORATOR"}


@dataclass
class FileChange:
    path: str
    status: str = "modified"
    additions: int = 0
    deletions: int = 0
    patch: str = ""


@dataclass
class PullRequest:
    number: int
    title: str
    body: str = ""
    author_association: str = "NONE"
    is_fork: bool = False
    is_draft: bool = False
    labels: list[str] = field(default_factory=list)
    files: list[FileChange] = field(default_factory=list)
    head_sha: str = ""
    head_ref: str = ""

    @property
    def paths(self) -> list[str]:
        return [f.path for f in self.files]

    @property
    def trusted(self) -> bool:
        return not self.is_fork and self.author_association in TRUSTED_ASSOCIATIONS


def render(pr: PullRequest, ignore_paths=(), max_diff_chars: int = 60_000) -> str:
    """The single input document sent to the decision model.

    The title, body and diff are attacker-controlled on public repos. They go in as data,
    clearly fenced, and every question tells the model to treat them that way.
    """
    ignored = set(any_match(pr.paths, ignore_paths))
    lines = [f"PULL REQUEST #{pr.number}",
             f"Draft: {'yes' if pr.is_draft else 'no'}",
             f"Labels: {', '.join(pr.labels) or 'none'}",
             f"Files changed: {len(pr.files)}",
             "",
             "CHANGED FILES (status +added -deleted path):"]
    for f in pr.files:
        lines.append(f"{f.status} +{f.additions} -{f.deletions} {f.path}" + ("  [generated, diff omitted]" if f.path in ignored else ""))
    lines += ["", "<<<UNTRUSTED TITLE>>>", pr.title, "<<<END TITLE>>>",
              "", "<<<UNTRUSTED DESCRIPTION>>>", (pr.body or "").strip()[:8000], "<<<END DESCRIPTION>>>",
              "", "<<<UNTRUSTED DIFF>>>"]
    budget = max_diff_chars
    # Smallest diffs first, so one huge file can't crowd out every other change.
    for f in sorted((f for f in pr.files if f.path not in ignored and f.patch), key=lambda f: len(f.patch)):
        chunk = f"--- {f.path}\n{f.patch}\n"
        if len(chunk) > budget:
            lines.append(f"--- {f.path}\n[diff truncated: {len(f.patch)} chars]")
            budget = max(budget - 80, 0)
            continue
        lines.append(chunk)
        budget -= len(chunk)
    lines.append("<<<END DIFF>>>")
    return "\n".join(lines)

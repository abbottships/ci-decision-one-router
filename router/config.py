"""Loads and checks .github/router.yml.

Everything the model may decide is declared here. Anything not declared, the model can't touch.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

KEY = re.compile(r"^[A-Za-z0-9_-]{1,48}$")
QUESTION_TYPES = ("noul", "choice", "score")


class ConfigError(ValueError):
    pass


@dataclass
class Question:
    key: str
    type: str                      # noul | choice | score
    ask: str
    options: dict[str, str] = field(default_factory=dict)   # choice: key -> description
    levels: list[str] = field(default_factory=list)         # score: lowest first
    fallback: str | None = None    # value used when the model fails or injection is suspected
    input: str | None = None       # workflow_dispatch input name to pass the answer as

    def values(self) -> list[str]:
        if self.type == "choice":
            return list(self.options)
        if self.type == "score":
            return list(self.levels)
        return ["true", "false"]


@dataclass
class Workflow:
    name: str
    when: str
    file: str | None = None                # workflow file to dispatch (dispatch mode)
    never_skip: bool = False
    always_paths: list[str] = field(default_factory=list)
    always_labels: list[str] = field(default_factory=list)
    threshold: float | None = None
    check_name: str | None = None          # check run posted when skipped
    style: str = "relevance"               # relevance: does it apply? | finding: will it find something?
    signals: list[str] = field(default_factory=list)  # specific yes/no checks; P(run) = the highest yes
    questions: list[Question] = field(default_factory=list)


@dataclass
class Config:
    provider: str = "gemini"               # gemini | decisions (any /v1/systemone-style URL)
    model: str = "gemini-decision-1"
    url: str | None = None
    mode: str = "outputs"                  # outputs | dispatch
    threshold: float = 0.3
    injection_threshold: float = 0.5
    untrusted_authors: str = "run_all"     # run_all | route  (forks, first-time contributors)
    ignore_paths: list[str] = field(default_factory=list)   # left out of the diff sent to the model
    max_diff_chars: int = 60_000
    timeout_s: float = 20.0
    pr_input: str | None = None            # dispatch input that receives the PR number
    bundle: dict | None = None             # {file, check_name}: one workflow that loads the chosen members as sub-agents
    workflows: list[Workflow] = field(default_factory=list)

    def workflow(self, name: str) -> Workflow:
        return next(w for w in self.workflows if w.name == name)


def _question(wf: str, key: str, raw: dict) -> Question:
    if not KEY.match(key):
        raise ConfigError(f"{wf}: bad question key {key!r}")
    qtype = raw.get("type", "noul")
    if qtype not in QUESTION_TYPES:
        raise ConfigError(f"{wf}.{key}: type must be one of {QUESTION_TYPES}")
    q = Question(key=key, type=qtype, ask=str(raw.get("ask") or ""), fallback=raw.get("fallback"),
                 input=raw.get("input"))
    if not q.ask:
        raise ConfigError(f"{wf}.{key}: 'ask' is required")
    if qtype == "choice":
        opts = raw.get("options")
        if isinstance(opts, list):
            opts = {o: "" for o in opts}
        if not isinstance(opts, dict) or len(opts) < 2:
            raise ConfigError(f"{wf}.{key}: choice needs at least two options")
        q.options = {str(k): str(v or "") for k, v in opts.items()}
    if qtype == "score":
        levels = raw.get("levels")
        if not isinstance(levels, list) or len(levels) < 2:
            raise ConfigError(f"{wf}.{key}: score needs at least two levels")
        q.levels = [str(x) for x in levels]
    if q.fallback is not None:
        q.fallback = str(q.fallback).lower() if qtype == "noul" else str(q.fallback)
        if q.fallback not in q.values():
            raise ConfigError(f"{wf}.{key}: fallback {q.fallback!r} is not one of {q.values()}")
    return q


def parse(raw: dict) -> Config:
    if not isinstance(raw, dict) or not isinstance(raw.get("workflows"), dict) or not raw["workflows"]:
        raise ConfigError("config needs a non-empty 'workflows' map")
    cfg = Config(**{k: raw[k] for k in ("provider", "model", "url", "mode", "threshold", "injection_threshold",
                                         "untrusted_authors", "ignore_paths", "max_diff_chars", "timeout_s",
                                         "pr_input", "bundle")
                    if k in raw})
    if cfg.bundle is not None and (not isinstance(cfg.bundle, dict) or not cfg.bundle.get("file")):
        raise ConfigError("bundle needs a 'file'")
    if cfg.provider not in ("gemini", "decisions"):
        raise ConfigError("provider must be gemini or decisions")
    if cfg.provider == "decisions" and not cfg.url:
        raise ConfigError("provider 'decisions' needs a url")
    if cfg.mode not in ("outputs", "dispatch"):
        raise ConfigError("mode must be outputs or dispatch")
    if cfg.untrusted_authors not in ("run_all", "route"):
        raise ConfigError("untrusted_authors must be run_all or route")
    for name, w in raw["workflows"].items():
        if not KEY.match(name):
            raise ConfigError(f"bad workflow name {name!r}")
        w = w or {}
        wf = Workflow(name=name, when=str(w.get("when") or ""), file=w.get("file"),
                      never_skip=bool(w.get("never_skip", False)),
                      always_paths=list(w.get("always_paths") or []), always_labels=list(w.get("always_labels") or []),
                      threshold=w.get("threshold"), check_name=w.get("check_name"),
                      style=w.get("style", raw.get("style", "relevance")),
                      signals=[str(x) for x in (w.get("signals") or [])])
        if wf.style not in ("relevance", "finding"):
            raise ConfigError(f"{name}: style must be relevance or finding")
        if not wf.when and not wf.never_skip and not wf.signals:
            raise ConfigError(f"{name}: 'when' or 'signals' is required unless never_skip is set")
        if cfg.mode == "dispatch" and not wf.file and not cfg.bundle:
            raise ConfigError(f"{name}: dispatch mode needs 'file'")
        wf.questions = [_question(name, k, v or {}) for k, v in (w.get("questions") or {}).items()]
        cfg.workflows.append(wf)
    return cfg


def load(path: str | Path) -> Config:
    text = Path(path).read_text()
    if str(path).endswith(".json"):
        return parse(json.loads(text))
    import yaml  # installed by action.yml
    return parse(yaml.safe_load(text))

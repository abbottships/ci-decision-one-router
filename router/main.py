"""Entry point for the Action.

Reads the pull_request event, decides, then:
  - writes step outputs: `decisions` (full JSON), `run_<workflow>` (true/false), `<workflow>__<question>` (answer)
  - in dispatch mode, dispatches each chosen workflow with its answers as inputs, and posts a
    skipped check run for each workflow it doesn't run
  - appends one JSON line to the decision log and writes a job summary
"""
from __future__ import annotations

import json
import os
import sys
import time

from .client import DecisionsClient
from .config import load
from .decide import Result, decide
from .github import GitHub, pr_from_event


def _out_key(s: str) -> str:
    return s.replace("-", "_")


def write_outputs(result: Result, path: str | None) -> dict[str, str]:
    outs = {"decisions": json.dumps(result.to_json(), separators=(",", ":"))}
    for name, d in result.workflows.items():
        outs[f"run_{_out_key(name)}"] = "true" if d.run else "false"
    for name, qs in result.answers.items():
        for key, a in qs.items():
            outs[f"{_out_key(name)}__{_out_key(key)}"] = a.value
    if result.injection_risk is not None:
        outs["injection_risk"] = f"{result.injection_risk:.3f}"
    if path:
        with open(path, "a") as f:
            for k, v in outs.items():
                f.write(f"{k}={v}\n")
    return outs


def summary(result: Result, pr_number: int) -> str:
    rows = ["| Workflow | Runs | Why |", "|---|---|---|"]
    for name, d in result.workflows.items():
        rows.append(f"| {name} | {'yes' if d.run else 'skipped'} | {d.reason} |")
    lines = [f"### Router decisions for #{pr_number}", "", *rows, ""]
    for name, qs in result.answers.items():
        for key, a in qs.items():
            lines.append(f"- `{name}.{key}` = **{a.value}** ({a.source})")
    if result.injection_risk is not None:
        lines.append(f"- injection risk: {result.injection_risk:.2f}")
    if result.model_ms is not None:
        lines.append(f"- model: {result.model_ms:.0f} ms, {result.input_tokens} input tokens")
    if result.error:
        lines.append(f"- **failed open:** {result.error}")
    return "\n".join(lines) + "\n"


def dispatch_inputs(cfg, result: Result, pr, workflows) -> dict[str, str]:
    inputs = {cfg.pr_input: str(pr.number)} if cfg.pr_input else {}
    for wf in workflows:
        for q in wf.questions:
            if q.input:
                inputs[q.input] = result.answers[wf.name][q.key].value
    return inputs


def dispatch_bundle(cfg, result: Result, pr, gh, ref: str | None = None, extra: dict | None = None,
                    post_checks: bool = True) -> bool:
    """One workflow for all members: each becomes a run_<name> input, so the bundle loads only those sub-agents.

    Returns True if the bundle was dispatched."""
    chosen = [wf for wf in cfg.workflows if result.workflows[wf.name].run]
    if not chosen:
        if post_checks:
            gh.skipped_check(cfg.bundle.get("check_name") or "router bundle", pr.head_sha,
                             "The router judged no review needed for this change.")
        return False
    inputs = dispatch_inputs(cfg, result, pr, cfg.workflows)
    for wf in cfg.workflows:
        inputs[f"run_{_out_key(wf.name)}"] = "true" if result.workflows[wf.name].run else "false"
    inputs.update(extra or {})
    gh.dispatch(cfg.bundle["file"], ref or pr.head_ref, inputs)
    return True


def replay(cfg, env, client) -> int:
    """Route a PR from another repository (e.g. a merged PR in an eval repo) and dispatch the bundle here.

    ROUTER_REPLAY_REPO / ROUTER_REPLAY_PR name the PR. The bundle runs in this repository on ROUTER_DISPATCH_REF
    (default: the current ref) and gets head_sha as an extra input. No checks are posted on the other repository."""
    target = GitHub(env["GITHUB_TOKEN"], env["ROUTER_REPLAY_REPO"])
    here = GitHub(env["GITHUB_TOKEN"], env["GITHUB_REPOSITORY"])
    number = int(env["ROUTER_REPLAY_PR"])
    pr = pr_from_event({"pull_request": target.pull(number)}, target)
    result = decide(cfg, pr, client)
    _report(result, pr, env)
    dispatched = False
    if cfg.bundle and env.get("ROUTER_REPLAY_DISPATCH", "true") == "true":
        dispatched = dispatch_bundle(cfg, result, pr, here, ref=env.get("ROUTER_DISPATCH_REF") or env.get("GITHUB_REF_NAME"),
                                     extra={"head_sha": pr.head_sha}, post_checks=False)
    print(f"router: replay of {env['ROUTER_REPLAY_REPO']}#{number}: bundle {'dispatched' if dispatched else 'not needed'}")
    return 0


def _report(result: Result, pr, env) -> None:
    write_outputs(result, env.get("GITHUB_OUTPUT"))
    if env.get("GITHUB_STEP_SUMMARY"):
        with open(env["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write(summary(result, pr.number))
    log_path = env.get("ROUTER_LOG", "router-decisions.jsonl")
    with open(log_path, "a") as f:
        f.write(json.dumps({"at": time.time(), "pr": pr.number, "sha": pr.head_sha, **result.to_json()}) + "\n")
    print(summary(result, pr.number))


def main(env=os.environ) -> int:
    cfg = load(env.get("ROUTER_CONFIG", ".github/router.yml"))
    key = env.get("ROUTER_API_KEY") or env.get("GEMINI_API_KEY")
    client = DecisionsClient(cfg.provider, cfg.model, key, cfg.url, cfg.timeout_s) if key or cfg.provider == "decisions" else None
    if env.get("ROUTER_REPLAY_REPO"):
        return replay(cfg, env, client)
    with open(env["GITHUB_EVENT_PATH"]) as f:
        event = json.load(f)
    if "pull_request" not in event:
        print("router: not a pull_request event, nothing to do")
        return 0
    gh = GitHub(env["GITHUB_TOKEN"], env["GITHUB_REPOSITORY"]) if env.get("GITHUB_TOKEN") else None
    pr = pr_from_event(event, gh)
    result = decide(cfg, pr, client)
    _report(result, pr, env)

    if cfg.mode == "dispatch" and gh is not None:
        if pr.is_fork:
            print("router: fork PR, can't dispatch on its head ref; leaving workflows to their own triggers")
            return 0
        if cfg.bundle:
            dispatch_bundle(cfg, result, pr, gh)
        else:
            for wf in cfg.workflows:
                d = result.workflows[wf.name]
                if d.run:
                    gh.dispatch(wf.file, pr.head_ref, dispatch_inputs(cfg, result, pr, [wf]))
                else:
                    gh.skipped_check(wf.check_name or wf.name, pr.head_sha,
                                     f"The router judged this check not needed ({d.reason}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())

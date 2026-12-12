# PR workflow router (private draft, not published)

One cheap decision-model call per pull request decides which expensive workflows run: agentic reviews, e2e suites, visual checks. Skipped workflows still report a passing check.

Design note: https://claude.ai/artifact/MPhCksxVKzfouWLuV1mm5q

## How it decides

1. `never_skip` workflows always run.
2. `always_paths` and `always_labels` force a run.
3. Forks and first-time contributors run everything (`untrusted_authors: run_all`).
4. If the model errors, times out or returns something off-schema, the workflow runs.
5. If `injection_risk` is at or above `injection_threshold`, everything runs and questions take their fallback.
6. Otherwise a workflow runs when P(needed) >= `threshold` (default 0.3, low on purpose).

All the questions go in **one** request to a decisions API:
- per workflow, a `noul` (yes/no probability): does this PR need it?
- per plugged-in question, a `noul`, `choice` or `score`, such as the review level for a later agentic review
- always, a `noul` for prompt injection

## Providers

| `provider` | Endpoint | Auth |
|---|---|---|
| `gemini` | `https://generativelanguage.googleapis.com/v1beta/decisions`, model `gemini-decision-1` | `GEMINI_API_KEY` |
| `decisions` | any `/v1/systemone`-style URL: a LiteLLM proxy, or vllm-sr serving d3 | bearer token |

## Modes

- `outputs`: the router is a job in the same workflow, and other jobs use `needs.route.outputs.run_<name>` and `<name>__<question>`. See `examples/route.yml`.
- `dispatch`: the router is the only `pull_request` workflow. It dispatches the chosen workflows on the PR branch with their answers as `workflow_dispatch` inputs, and posts a `skipped` check run for the rest. Fork PRs can't be dispatched, so it leaves them alone. See `examples/gh-aw-router.yml`.

## Layout

- `router/`: config, globs, PR rendering, client, decide, GitHub calls, entry point
- `action.yml`: composite Action
- `tests/`: `python3 -m unittest` against a fake decisions server, standard library only plus PyYAML for `.yml` configs
- `eval/collect.py`: pulls merged PRs and their workflow runs from a repo with `gh`, for the replay eval

## Live replay against github/gh-aw

Runs the real pipeline on Actions for merged gh-aw PRs, without touching gh-aw:

1. `replay.yml` (dispatch with `pr_number`) routes that gh-aw PR with `.github/router-replay.yml` and, if any reviewer is chosen, dispatches the master reviewer here with `head_sha` and one `run_<reviewer>` flag each.
2. `gh-aw-master-reviewer.md` checks out `github/gh-aw` at the PR head as data, prefetches the PR metadata and diff, loads only the chosen reviewers as inline sub-agents (`{{#if}}` blocks), and sets the model level from the router (`model: router/<level>`). `safe-outputs: staged: true`, so the one combined comment is only previewed.
3. `eval/live_replay.py` picks held-out PRs, dispatches them and compares job minutes and findings with what gh-aw's own six reviewers did on the same commit (from `eval/data/gh-aw.jsonl`, not committed).

The sub-agent prompts are condensed from gh-aw's reviewer workflows (MIT), keeping each one's focus and no-action rule.

Secrets: `GEMINI_API_KEY`, plus the engine's credential (`COPILOT_GITHUB_TOKEN` for `engine: copilot`; Anthropic WIF via `engine.auth` needs no secret).

## Still to do

- `eval/label.py`: decide from the jobs whether each agentic run produced real output or a noop
- `eval/replay.py`: compare run-all, today's globs and labels, and the router (skip rate, missed runs, cost, latency)
- Check the Gemini endpoint against the official docs with a real key

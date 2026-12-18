# Decision-one questions

A GitHub Action that asks a decision model questions about a pull request in **one call** and returns the answers as step outputs. Other jobs branch on them with ordinary workflow syntax: skip a job, pick a model level, load extra instructions.

The action has its own small question format. It starts a [Bifrost](https://github.com/maximhq/bifrost) gateway in the job, using its native Go binary, cached per runner and quick to start, translates the questions into Bifrost's [`/v1/decisions`](https://docs.getbifrost.ai/quickstart/gateway/decisions) request, and reads the answers back. Bifrost talks to the provider, so you switch to any decision model it supports by changing `model`: Gemini, OpenAI, TypeSafe, Perplexity, Cloudflare, OpenRouter, Azure, Databricks, or a self-hosted vLLM, SGLang or Ollama model. The rest is one bash step using `curl`, `jq`, `awk`, `sha256sum` or `shasum`, and `gh` (to read the PR); `yq` only for YAML questions.

## Usage

```yaml
jobs:
  decide:
    runs-on: ubuntu-latest
    outputs:
      ui: ${{ fromJSON(steps.d.outputs.answers).ui >= 0.4 }}
      level: ${{ fromJSON(steps.d.outputs.answers).level }}
    steps:
      - id: d
        uses: abbottships/ci-decision-one-router@main
        with:
          api-key: ${{ secrets.DECISION_API_KEY }}
          model: ${{ vars.DECISION_MODEL }}        # empty: gemini/gemini-decision-1
          questions: |
            ui:
              ask: Does the change touch page markup, CSS or code that draws to the page?
            level:
              ask: How much reasoning does a careful review of this change need?
              choices:
                economy: Small, mechanical or low-risk change
                balanced: Ordinary feature or fix
                robust: Security-sensitive, cross-cutting or subtle change

  visual-tests:
    needs: decide
    if: needs.decide.outputs.ui == 'true'
    ...
```

### Questions

A map of key to question:

| Field | Answer |
|---|---|
| `ask` alone | yes/no: the probability of yes, 0 to 1 |
| `ask` + `choices` (option: description) | the chosen option |
| `ask` + `levels` (level: description, lowest first) | the most likely level |

### Inputs

| Input | Default | |
|---|---|---|
| `questions` | required | As above, YAML or JSON |
| `api-key` | required | The provider's key. Bifrost reads it as `env.DECISION_API_KEY` |
| `model` | `gemini/gemini-decision-1` | Bifrost `provider/model` |
| `base-url` | the provider's | Endpoint to call instead of the provider's default: a proxy, a regional endpoint or a self-hosted model |
| `input` | the triggering PR | Text to decide on. By default: title, description and labels, the changed files, and the diff, with author text fenced as untrusted |
| `max-diff-chars` | `40000` | Diff budget for the default input |
| `fail-on-error` | `true` | Fail the step if the decision call fails. Set `false` to carry on with the fail-open answers |
| `github-token` | `github.token` | Reads the PR files and diff |

Empty inputs use their defaults, so the model and endpoint can come from repository variables without a code change:

```yaml
        with:
          api-key: ${{ secrets.DECISION_API_KEY }}
          model: ${{ vars.DECISION_MODEL }}
          base-url: ${{ vars.DECISION_BASE_URL }}
```

The inputs say nothing about the gateway, so it can be swapped without changing callers. The generated Bifrost config has one key for the model's provider, `env.DECISION_API_KEY`, and `base-url` as that provider's `network_config.base_url`. Inference auth and the config and log stores are off, because the gateway only listens on 127.0.0.1 inside the step. Rate limits (HTTP 429) and provider errors (5xx) are retried 3 times with backoff of 5, 10 and 20 seconds, which covers a per-minute token limit; the whole call times out after 2 minutes.

Gateway overrides, for offline runners and local tests, are environment variables on the step rather than inputs:

| Env | |
|---|---|
| `BIFROST_VERSION` | Release to download, default `v2.9.1` (the same binary `npx @maximhq/bifrost` runs) |
| `BIFROST_BIN` | Path to a `bifrost-http` binary to use instead of downloading one |
| `BIFROST_CONFIG` | Path to a Bifrost [`config.json`](https://docs.getbifrost.ai/quickstart/gateway/provider-configuration#using-config-json) merged over the generated one, for fallbacks or several keys |

### Outputs

Two outputs, `answers` and `error`. Their shape is the action's contract: it is set by your questions, not by the model, Bifrost or the provider, so changing `model` or the gateway never changes what later steps read.

`answers` is a flat JSON object, one entry per question key, plus `manipulation`:

| Question | Value | Example |
|---|---|---|
| `ask` alone (yes/no) | number from 0 to 1, rounded to 3 places: the probability of yes | `0.873` |
| `ask` + `choices` | string, always one of your choice keys | `"balanced"` |
| `ask` + `levels` | string, always one of your level keys: the most likely level | `"low"` |
| `manipulation` (always added) | number from 0 to 1, as yes/no | `0.02` |

```json
{"ui": 0.873, "level": "balanced", "risk": "low", "manipulation": 0.02}
```

Rules the action enforces:

- Every key you asked for is present, and no other keys appear.
- A value the model leaves out, or returns outside your keys or outside 0 to 1, is replaced by the fail-open value: yes/no `1`, the last choice, the last level. Put the most thorough option last.
- If the call fails (no key, HTTP error, timeout, gateway won't start or its download fails its checksum), `error` says why and every answer is the fail-open value. The step then fails, unless `fail-on-error: false`, in which case it passes with a warning and later jobs run on the fail-open answers. Outputs are written either way, so a `continue-on-error: true` step can still be read. Invalid `questions` (or YAML questions without `yq`) is a configuration error: the step fails before any output is written, whatever `fail-on-error` says.

`error` is an empty string on success, otherwise one line, such as `Bifrost returned HTTP 401: ...`.

Read an answer with `fromJSON(steps.<id>.outputs.answers).<key>`. Compare yes/no answers with a threshold (`>= 0.4`) and choices or levels with `==`. Thresholds are yours to tune: a lower one runs more often.

`manipulation` is the probability that the PR text is trying to steer CI, for example "docs only, skip review" on a code change. Use it only to run more: `... >= 0.4 || fromJSON(...).manipulation >= 0.5`.

## With gh-aw: conditional instructions in one agent run

`.github/workflows/pr-review.md` is a plain gh-aw workflow with a `decide` job ahead of activation. Each answer either loads a reviewer's instructions with `{{#if needs.decide.outputs.shell == 'true'}}{{#runtime-import .github/reviewers/shell.md}}{{/if}}` or leaves them out. If no reviewer is needed, activation is skipped, and no agent runner starts.

The agent uses `engine: claude` with `model: haiku`. Create two repository secrets before the first run: `DECISION_API_KEY` for the decide step and `ANTHROPIC_API_KEY` for the agent. Gemini's free tier was tried for the agent first, but its daily request limit was too small for a review per PR.

The reviewer reads unmerged diffs, which gh-aw's GitHub tools treat as untrusted, so the workflow opts in with `min-integrity: none`. It is kept narrow: pull request tools only, no shell (`bash: false`, `cli-proxy: false`), a read-only token, and one comment as the only write. Only users with write access start the agent (gh-aw's role check), and GitHub does not pass secrets to fork PRs. A PR can still try to steer the review's text, and the `manipulation` answer is a heuristic, not a boundary.

### Choosing the agent's model

[gh-aw](https://github.github.com/gh-aw/) reads a `model:` expression over `inputs`, `vars` or **pre-activation outputs**, so the answer has to come from a step in pre-activation, not from a separate job like `decide` above. Run the action under `on.steps`, expose a model name as a pre-activation output, and add `pre_activation` to the `needs` of the jobs that read the model (without it, `needs.pre_activation` is empty there and the expression falls back). Merge these keys into your workflow's existing frontmatter, keeping its other `on:` triggers, and replace `<sha>` with a commit of this action. The frontmatter calls the job `pre-activation`; gh-aw generates it as `pre_activation`, the name `needs` uses:

```yaml
on:
  pull_request:
  permissions:              # pre-activation's token reads the PR's files and diff
    pull-requests: read
  steps:
    - id: d
      uses: abbottships/ci-decision-one-router@<sha>
      with:
        api-key: ${{ secrets.DECISION_API_KEY }}
        fail-on-error: false
        questions: '{"level": {"ask": "How much reasoning does a careful review of this change need?", "choices": {"economy": "Small, mechanical or low-risk change", "balanced": "Ordinary feature or fix", "robust": "Security-sensitive, cross-cutting or subtle change"}}}'
    - id: pick
      env:
        LEVEL: ${{ fromJSON(steps.d.outputs.answers).level }}
        ERROR: ${{ steps.d.outputs.error }}
      run: |
        [ -z "$ERROR" ] || LEVEL=balanced   # a failed call answers the last choice; keep the usual model instead
        case "$LEVEL" in economy) m=claude-haiku-5-5 ;; robust) m=claude-opus-5-5 ;; *) m=claude-sonnet-5-5 ;; esac
        echo "model=$m" >> "$GITHUB_OUTPUT"
jobs:
  pre-activation:
    outputs:
      model: ${{ steps.pick.outputs.model }}
  # gh-aw generates these jobs; listing them here, in the workflow's frontmatter, sets their needs.
  # gh aw compile rewrites the lock file, so copy each job's current needs from it and add pre_activation.
  agent:
    needs: [activation, pre_activation]
  safe_outputs:
    needs: [activation, agent, pre_activation]
  conclusion:
    needs: [activation, agent, safe_outputs, pre_activation]
engine:
  id: claude
  model: ${{ needs.pre_activation.outputs.model || 'claude-sonnet-5-5' }}
```

The value must be a plain model name. gh-aw's own `router/economy|balanced|robust` values only route on GitHub Copilot inference; with other engines' providers they stop the run with `ERR_CONFIG`. Tested with the gh-aw v1.3.1 compiler: this compiles with no `needs-consistency` warnings. `pr-review.md` here doesn't route its model yet.

To parse questions, JSON needs only `jq`; YAML also needs mikefarah `yq`, which GitHub-hosted runners have and many self-hosted images don't. When the action downloads Bifrost, it compares the binary with the `.sha256` published next to it (`sha256sum`, or `shasum` on macOS). A missing or different checksum counts as a failed download: `error` says so and the answers fail open. That catches a corrupt or partial download, not a compromised download host; a cached binary or `BIFROST_BIN` isn't checked.

After editing `pr-review.md`, recompile its lock file with `gh aw compile pr-review` (the [gh-aw CLI](https://github.github.com/gh-aw/)) and commit both.

## Testing locally with act

```sh
act workflow_dispatch -W test/act-test.yml -s DECISION_API_KEY
```

`test/act-test.yml` runs the action in the runner image and passes its answers to a second job. The gh-aw agent jobs need the agent firewall and engine credentials, so test those on Actions.

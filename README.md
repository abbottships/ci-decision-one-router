# Decision-one questions

A GitHub Action that asks a decision model questions about a pull request in **one call** and returns the answers as step outputs. Other jobs branch on them with ordinary workflow syntax: skip a job, pick a model level, load extra instructions.

The action has its own small question format. It starts a [Bifrost](https://github.com/maximhq/bifrost) gateway in the job, using its native Go binary, cached per runner and quick to start,, translates the questions into Bifrost's [`/v1/decisions`](https://docs.getbifrost.ai/quickstart/gateway/decisions) request, and reads the answers back. Bifrost talks to the provider, so you switch to any decision model it supports by changing `model`: Gemini, OpenAI, TypeSafe, Perplexity, Cloudflare, OpenRouter, Azure, Databricks, or a self-hosted vLLM, SGLang or Ollama model. The rest is `curl` and `jq` in one bash step.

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
| `config` | none | Path to a Bifrost `config.json` to merge over the generated one, for fallbacks, several keys or a custom provider ([format](https://docs.getbifrost.ai/quickstart/gateway/provider-configuration#using-config-json)) |
| `input` | the triggering PR | Text to decide on. By default: title, description and labels, the changed files, and the diff, with author text fenced as untrusted |
| `max-diff-chars` | `40000` | Diff budget for the default input |
| `bifrost-version` | pinned (`v2.9.1`) | Bifrost release to download (the same binary `npx @maximhq/bifrost` runs) |
| `bifrost-bin` | none | Path to a `bifrost-http` binary to use instead, for offline runners or local tests |
| `github-token` | `github.token` | Reads the PR files and diff |

Empty inputs use their defaults, so the model can come from a repository variable without a code change.

The generated Bifrost config has one key for the model's provider, `env.DECISION_API_KEY`. Inference auth and the config and log stores are off, because the gateway only listens on 127.0.0.1 inside the step.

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
- If the call fails (no key, HTTP error, timeout, gateway won't start), every answer is the fail-open value and `error` says why. The step still succeeds, so CI never blocks on the router. Only a mistake in the workflow itself fails the step: questions that are not valid YAML, or no `input` outside a pull request.

`error` is an empty string on success, otherwise one line, such as `Bifrost returned HTTP 401: ...`.

Read an answer with `fromJSON(steps.<id>.outputs.answers).<key>`. Compare yes/no answers with a threshold (`>= 0.4`) and choices or levels with `==`.

`manipulation` is the probability that the PR text is trying to steer CI, for example "docs only, skip review" on a code change. Use it only to run more: `... >= 0.4 || fromJSON(...).manipulation >= 0.5`.

## With gh-aw: conditional instructions in one agent run

`.github/workflows/pr-review.md` is a plain gh-aw workflow with a `decide` job ahead of activation. Each answer either loads a reviewer's instructions with `{{#if needs.decide.outputs.shell == 'true'}}{{#runtime-import .github/reviewers/shell.md}}{{/if}}` or leaves them out. If no reviewer is needed, activation is skipped, and no agent runner starts.

The workflow doesn't yet set the model level from the decide job. gh-aw only routes a `model:` expression that reads `inputs`, `vars` or pre-activation outputs, and pre-activation steps only expose `<id>_result`. A router value that comes from a job output stops the run with `ERR_CONFIG`.

## Testing locally with act

```sh
act workflow_dispatch -W test/act-test.yml -s DECISION_API_KEY
```

`test/act-test.yml` runs the action in the runner image and passes its answers to a second job. The gh-aw agent jobs need the agent firewall and engine credentials, so test those on Actions.

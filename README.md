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

- `answers`: JSON map of key to answer. Read an answer with `fromJSON(steps.<id>.outputs.answers).<key>`.
- `error`: empty on success. If the call fails, the answers fail open: yes/no returns 1, choices return the last option and levels return the top level. Put the most thorough option last.

`answers.manipulation` is always included. It is the probability that the PR text is trying to steer CI, for example "docs only, skip review" on a code change. Use it only to run more: `... >= 0.4 || fromJSON(...).manipulation >= 0.5`.

## With gh-aw: conditional instructions in one agent run

`.github/workflows/pr-review.md` is a plain gh-aw workflow with a `decide` job ahead of activation. Each answer either loads a reviewer's instructions with `{{#if needs.decide.outputs.shell == 'true'}}{{#runtime-import .github/reviewers/shell.md}}{{/if}}` or leaves them out. If no reviewer is needed, activation is skipped, and no agent runner starts.

The workflow doesn't yet set the model level from the decide job. gh-aw only routes a `model:` expression that reads `inputs`, `vars` or pre-activation outputs, and pre-activation steps only expose `<id>_result`. A router value that comes from a job output stops the run with `ERR_CONFIG`.

## Testing locally with act

```sh
act workflow_dispatch -W test/act-test.yml -s DECISION_API_KEY
```

`test/act-test.yml` runs the action in the runner image and passes its answers to a second job. The gh-aw agent jobs need the agent firewall and engine credentials, so test those on Actions.

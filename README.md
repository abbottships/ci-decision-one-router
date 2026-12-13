# Decision-one questions

A GitHub Action that asks a decision model questions about a pull request in **one call** and returns the answers as step outputs. Other jobs branch on them with ordinary workflow syntax: skip a job, pick a model level, load extra instructions.

It's a single bash step that uses `curl` and `jq`. It calls the Gemini Decisions API directly, or any provider that speaks the systemone format: a LiteLLM proxy (`/v1/systemone`), which fronts Gemini, OpenAI, Perplexity, Cloudflare and others, or OpenRouter (`/api/alpha/decisions`). A call costs a fraction of a cent and takes about half a second.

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
          api-key: ${{ secrets.GEMINI_API_KEY }}
          questions: |
            ui:
              type: noul
              instructions: Does the change touch page markup, CSS or code that draws to the page?
            level:
              type: choice
              instructions: How much reasoning does a careful review of this change need?
              criteria:
                economy: Small, mechanical or low-risk change
                balanced: Ordinary feature or fix
                robust: Security-sensitive, cross-cutting or subtle change

  visual-tests:
    needs: decide
    if: needs.decide.outputs.ui == 'true'
    ...
```

### Inputs

| Input | Default | |
|---|---|---|
| `questions` | required | YAML or JSON map of key to question, in the Decisions API format: `type` (`noul`, `choice`, `score`), `instructions`, optional `criteria` |
| `api-key` | required | Provider API key |
| `url` | Gemini | Decisions endpoint, for example `https://litellm.example/v1/systemone` |
| `format` | from `url` | `gemini` (`x-goog-api-key`, text in `input`) or `systemone` (Bearer, text in `state`) |
| `model` | `gemini-decision-1` | Provider model, or a LiteLLM model alias |
| `input` | the triggering PR | Text to decide on. By default: title, description and labels, the changed files, and the diff, with author text fenced as untrusted |
| `max-diff-chars` | `40000` | Diff budget for the default input |
| `github-token` | `github.token` | Reads the PR files and diff |

Empty inputs use their defaults, so the provider can come from repository variables without a code change:

```yaml
api-key: ${{ secrets.DECISION_API_KEY }}
url: ${{ vars.DECISION_URL }}
model: ${{ vars.DECISION_MODEL }}
```

### Outputs

- `answers`: JSON map of key to answer. `noul` gives a probability from 0 to 1, `choice` gives the chosen option, and `score` gives the score. Read an answer with `fromJSON(steps.<id>.outputs.answers).<key>`.
- `error`: empty on success. If the call fails, the answers fail open: `noul` returns 1, `choice` returns the last option and `score` returns the top level. Order choices so that the most thorough option comes last.

`answers.manipulation` is always included. It is the probability that the PR text is trying to steer CI, for example "docs only, skip review" on a code change. Use it only to run more: `... >= 0.4 || fromJSON(...).manipulation >= 0.5`.

## With gh-aw: conditional instructions in one agent run

`.github/workflows/pr-review.md` is a plain gh-aw workflow with a `decide` job ahead of activation. Each answer either loads a reviewer's instructions with `{{#if needs.decide.outputs.shell == 'true'}}{{#runtime-import .github/reviewers/shell.md}}{{/if}}` or leaves them out. If no reviewer is needed, activation is skipped, and no agent runner starts.

The workflow doesn't yet set the model level from the decide job. gh-aw only routes a `model:` expression that reads `inputs`, `vars` or pre-activation outputs, and pre-activation steps only expose `<id>_result`. A router value that comes from a job output stops the run with `ERR_CONFIG`.

## Testing locally with act

`test/act-test.yml` runs the action in the runner image and passes its answers to a second job through job outputs:

```sh
act workflow_dispatch -W test/act-test.yml -s DECISION_API_KEY        # Gemini
litellm --config test/litellm.yaml --port 4000 &                        # or through a LiteLLM proxy
act workflow_dispatch -W test/act-test.yml -s DECISION_API_KEY=sk-local-test \
  --var DECISION_URL=http://localhost:4000/v1/systemone --var DECISION_MODEL=decide --container-options "--network host"
```

The gh-aw agent jobs need the agent firewall and engine credentials, so test those on Actions.

---
name: PR review
description: One reviewer run per PR. A decision-one call picks which specialist instructions load.
on:
  pull_request:
    types: [opened, synchronize, reopened]
permissions:
  contents: read
  pull-requests: read
jobs:
  decide:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      pull-requests: read
    outputs:
      shell: ${{ fromJSON(steps.d.outputs.answers).shell >= 0.4 || fromJSON(steps.d.outputs.answers).manipulation >= 0.5 }}
      workflow: ${{ fromJSON(steps.d.outputs.answers).workflow >= 0.4 || fromJSON(steps.d.outputs.answers).manipulation >= 0.5 }}
      docs: ${{ fromJSON(steps.d.outputs.answers).docs >= 0.4 || fromJSON(steps.d.outputs.answers).manipulation >= 0.5 }}
      level: ${{ fromJSON(steps.d.outputs.answers).level }}
    steps:
      - uses: actions/checkout@v4
        with:
          sparse-checkout: action.yml
          sparse-checkout-cone-mode: false
      - id: d
        uses: ./
        with:
          api-key: ${{ secrets.DECISION_API_KEY }}
          model: ${{ vars.DECISION_MODEL }}   # Bifrost provider/model; empty: gemini/gemini-decision-1
          questions: |
            shell:
              ask: Does the diff change shell code, such as run blocks in action.yml or workflow files?
            workflow:
              ask: Does the diff change a GitHub Actions or gh-aw workflow definition (triggers, jobs, permissions, outputs)?
            docs:
              ask: Does the diff change documentation, or change behaviour that the README documents?
            level:
              ask: How much reasoning does a careful review of this change need?
              choices:
                economy: Small, mechanical or low-risk change
                balanced: Ordinary feature or fix
                robust: Security-sensitive, cross-cutting or subtle change
  activation:
    needs: [decide]
    if: needs.decide.outputs.shell == 'true' || needs.decide.outputs.workflow == 'true' || needs.decide.outputs.docs == 'true'
engine: agy   # Gemini via GEMINI_API_KEY, on the Gemini API free tier
model: gemini-3.6-flash   # the default 3.8 Flash preview returned 503 "high demand" on the free tier
# Gemini rarely reports prompt-cache hits on short turns, so the default guardrail (5 misses in a row) stopped a normal run.
max-turn-cache-misses: 30
# The decide job's level isn't used for the model yet: gh-aw only reads model expressions over inputs, vars or
# pre-activation outputs, and model routing (model: router) isn't available for Gemini engines.
tools:
  github:
    toolsets: [pull_requests, repos]
safe-outputs:
  add-comment:
    max: 1
---
# PR review

Review pull request #${{ github.event.pull_request.number }}. Read its diff with the GitHub tools. Post one comment with a short section for each review below, or call `noop` if none of them finds anything.

{{#if needs.decide.outputs.shell == 'true'}}
{{#runtime-import .github/reviewers/shell.md}}
{{/if}}

{{#if needs.decide.outputs.workflow == 'true'}}
{{#runtime-import .github/reviewers/workflow.md}}
{{/if}}

{{#if needs.decide.outputs.docs == 'true'}}
{{#runtime-import .github/reviewers/docs.md}}
{{/if}}

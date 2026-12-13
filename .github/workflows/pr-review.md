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
          url: ${{ vars.DECISION_URL }}       # empty: Gemini; or a LiteLLM /v1/systemone, OpenRouter, ...
          model: ${{ vars.DECISION_MODEL }}   # empty: gemini-decision-1
          questions: |
            shell:
              type: noul
              instructions: Does the diff change shell code, such as run blocks in action.yml or workflow files?
            workflow:
              type: noul
              instructions: Does the diff change a GitHub Actions or gh-aw workflow definition (triggers, jobs, permissions, outputs)?
            docs:
              type: noul
              instructions: Does the diff change documentation, or change behaviour that the README documents?
            level:
              type: choice
              instructions: How much reasoning does a careful review of this change need?
              criteria:
                economy: Small, mechanical or low-risk change
                balanced: Ordinary feature or fix
                robust: Security-sensitive, cross-cutting or subtle change
  activation:
    needs: [decide]
    if: needs.decide.outputs.shell == 'true' || needs.decide.outputs.workflow == 'true' || needs.decide.outputs.docs == 'true'
engine: copilot
# gh-aw only routes a model expression that reads inputs, vars or pre-activation outputs, so a router
# level from the decide job can't be used here yet (ERR_CONFIG at run time). Let gh-aw route instead.
model: router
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

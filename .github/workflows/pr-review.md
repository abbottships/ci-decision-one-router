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
engine: claude   # ANTHROPIC_API_KEY secret
model: haiku     # gh-aw alias for the current Claude Haiku model
# The decide job's level isn't used for the model yet: gh-aw only reads model expressions over inputs, vars or
# pre-activation outputs.
tools:
  github:
    toolsets: [pull_requests]
    # A PR's diff and file patches have `none` integrity until merged, so a reviewer must opt in to read them.
    # Kept narrow: read-only token, pull request tools only, and the only write is one comment via safe-outputs.
    min-integrity: none
  bash: false   # the reviewer reads the diff through the GitHub tools; no shell
  cli-proxy: false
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

---
on:
  workflow_dispatch:
    inputs:
      pr_number:
        type: string
        required: true
      ui_review:
        type: string
        default: "false"
      test_review:
        type: string
        default: "false"
      review_level:
        type: string
        default: "balanced"
        options: [economy, balanced, robust]
permissions:
  contents: read
  pull-requests: read
engine: copilot
model: router/${{ github.event.inputs.review_level }}
safe-outputs:
  add-comment:
---
# Master reviewer

Review pull request #${{ github.event.inputs.pr_number }} with reasoning level ${{ github.event.inputs.review_level }}.

{{#if github.event.inputs.ui_review == 'true'}}
Delegate the UI part of the review to the `ui-reviewer` sub-agent.
{{#runtime-import? .github/agents/ui-reviewer.md}}
{{/if}}

{{#if github.event.inputs.test_review == 'true'}}
Also check the quality of any changed tests.
{{/if}}

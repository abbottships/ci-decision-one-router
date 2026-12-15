## Workflow review

Review the changed GitHub Actions and gh-aw workflow definitions. Look for permissions broader than needed, secrets or untrusted PR text reaching places they shouldn't, wrong `needs`/`if`/output wiring between jobs, and triggers that run more than intended. Comment only on changed lines. If there is nothing worth fixing, say "Workflows: nothing to fix."

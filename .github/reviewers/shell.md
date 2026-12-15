## Shell review

Review the changed shell: `run:` blocks in `action.yml` and in workflows. Look for unquoted expansions, workflow expressions interpolated straight into scripts instead of passed through env, missing error handling or `pipefail`, commands that behave differently on the runner (GNU vs BSD, mikefarah `yq`), and failures that are swallowed. Comment only on changed lines. If there is nothing worth fixing, say "Shell: nothing to fix."

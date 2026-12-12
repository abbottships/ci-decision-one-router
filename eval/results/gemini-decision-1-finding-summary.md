| workflow | PRs | ran today | useful | router runs | useful kept | useful missed | agent min saved |
|---|---|---|---|---|---|---|---|
| pr-code-quality-reviewer | 299 | 233 | 151 | 238 | 135 | 16 | 107 |
| ponytail-reviewer | 299 | 235 | 18 | 220 | 17 | 1 | 154 |
| mattpocock-skills-reviewer | 299 | 229 | 178 | 250 | 149 | 29 | 221 |
| pr-specification-reviewer | 299 | 137 | 35 | 181 | 27 | 8 | 145 |
| test-quality-sentinel | 299 | 250 | 74 | 153 | 47 | 27 | 446 |
| design-decision-gate | 299 | 26 | 17 | 56 | 2 | 15 | 60 |
| **all** | 1794 | 1110 | 473 | 1098 | 377 | 96 | 1133 |

Router calls: 299, errors (failed open): 0
Latency p50 466 ms, p95 713 ms
Input tokens p50 5993; cost per PR at $0.1/M: $0.00077
Highest injection scores: #83728 0.17, #83525 0.18, #84736 0.30

Useful runs the router would have skipped:
#85003 pr-code-quality-reviewer p=0.17694849159064271: Add regression coverage for shadowed Number.parseInt
#85057 pr-code-quality-reviewer p=0.2222239510323691: Defer Graft report formatting to an inline skill
#84821 pr-code-quality-reviewer p=0.2532655512454647: [duplicate-code] Duplicate Code: consolidate linter AST helpers into a
#84739 pr-code-quality-reviewer p=0.2640944249290474: Align specification docs with implementation
#84589 pr-code-quality-reviewer p=0.1759839135791104: [ca] chore: update Pi CLI to 1.7.0
#84253 pr-code-quality-reviewer p=0.2271596885982957: Run the scooby-doo work queue pool every 1h
#84452 pr-code-quality-reviewer p=0.26141388648476876: [duplicate-code] Refactor: extract compareSlashCommandRoutes comparato
#84143 pr-code-quality-reviewer p=0.1635228080837304: [lint-monster] Do not treat buffer length checks as buffer reads
#84147 pr-code-quality-reviewer p=0.298781389213046: [test-parallel] Parallelize safe outcome evaluation tests
#84066 pr-code-quality-reviewer p=0.2797927990395239: chore(workflows): enable adaptive routing observe on 5 workflows
#83945 pr-code-quality-reviewer p=0.2256458142671736: Harden threat verdict checks and clarify connector help
#83903 pr-code-quality-reviewer p=0.22489957924892043: Complete package specification API coverage
#83757 pr-code-quality-reviewer p=0.21634175082306092: [test-parallel] Parallelize independent outcome tests
#83751 pr-code-quality-reviewer p=0.2790769649489168: [go-osv] docs: record Go dependency advisories without an eligible fix
#83550 pr-code-quality-reviewer p=0.24926031961091324: Prefer the Responses API for MAI Code 2 in Copilot
#83512 pr-code-quality-reviewer p=0.26760264006170253: Persist threat detection results in unified sessions
#83481 ponytail-reviewer p=0.26724941317038825: Track NaN guards by scope binding
#84926 mattpocock-skills-reviewer p=0.21838864617111045: [ca] chore: refresh yamllint image digest
#85003 mattpocock-skills-reviewer p=0.27609449780779116: Add regression coverage for shadowed Number.parseInt
#84876 mattpocock-skills-reviewer p=0.1435512575149984: [lint-monster] Use the workflow directory constant for legacy dispatch
#84837 mattpocock-skills-reviewer p=0.22648462233994582: Fix open Dependabot security alerts
#84808 mattpocock-skills-reviewer p=0.21607548633554732: [test-parallel] Parallelize safe CLI session tests
#84779 mattpocock-skills-reviewer p=0.26906628623206225: [test-parallel] Parallelize safe CLI test subtests
#84589 mattpocock-skills-reviewer p=0.12519934552049863: [ca] chore: update Pi CLI to 1.7.0
#84755 mattpocock-skills-reviewer p=0.2922818774613023: Fix stale MCP access-control specification pin
#84223 mattpocock-skills-reviewer p=0.15339998289604173: [ca] chore: update Pi CLI to 1.6.1
#84367 mattpocock-skills-reviewer p=0.22056036403033416: Bump default firewall to v0.29.23
#84384 mattpocock-skills-reviewer p=0.20434091623399442: [test-parallel] test: parallelize isolated PR description tests
#84408 mattpocock-skills-reviewer p=0.1205379900385189: [test-parallel] test: parallelize independent project tests
#84439 mattpocock-skills-reviewer p=0.264714933099035: [test-parallel] test: parallelize safe remote workflow tests
#84441 mattpocock-skills-reviewer p=0.19042324985170586: Update GitHub MCP access-control specification pin
#84521 mattpocock-skills-reviewer p=0.19135578478187001: [test-parallel] Add parallelism to safe CLI tests
#84522 mattpocock-skills-reviewer p=0.1793861233398617: [lint-monster] Use slices.Sort for string slices
#84526 mattpocock-skills-reviewer p=0.11402354074904805: chore: ignore .omp/ agent session state
#84459 mattpocock-skills-reviewer p=0.19829636416516128: [test-parallel] [test] Parallelize safe Go tests in batch 411
#84143 mattpocock-skills-reviewer p=0.2414396006960545: [lint-monster] Do not treat buffer length checks as buffer reads
#84097 mattpocock-skills-reviewer p=0.27571208696799276: Clarify optional `rule_id` in ESLint Refiner prompt
#84076 mattpocock-skills-reviewer p=0.27696778644690784: [test-parallel] Parallelize independent parse command tests
#83974 mattpocock-skills-reviewer p=0.19406674353882658: [testify-expert] Improve Test Quality: pkg/agentdrain/anomaly_test.go
#84066 mattpocock-skills-reviewer p=0.1361086829673945: chore(workflows): enable adaptive routing observe on 5 workflows
#83927 mattpocock-skills-reviewer p=0.1340640603507789: [test-parallel] Parallelize independent CLI tests
#83757 mattpocock-skills-reviewer p=0.1637029775638936: [test-parallel] Parallelize independent outcome tests
#83751 mattpocock-skills-reviewer p=0.21123712685976806: [go-osv] docs: record Go dependency advisories without an eligible fix
#83731 mattpocock-skills-reviewer p=0.15574274743006922: Refresh cached actions and add upgrade target
#83728 mattpocock-skills-reviewer p=0.20630408364227748: Suppress RGS-018 for checksum-verified CycloneDX download
#83687 mattpocock-skills-reviewer p=0.18968735428978103: [test-parallel] test: parallelize independent outcome subtest
#84613 pr-specification-reviewer p=0.21639922668512457: Filter inherited credentials from sandboxed run steps
#84754 pr-specification-reviewer p=0.12447120382632743: [test-parallel] test: parallelize independent secret tests
#84392 pr-specification-reviewer p=0.24185451437031727: Use null supported_efforts for Goose Copilot model selection
#84067 pr-specification-reviewer p=0.29313559404738154: Restrict token-bearing local servers to loopback and Docker bridge
#84078 pr-specification-reviewer p=0.15666662460939404: Warn or fail when enabling routing learning on pull_request triggers
#83906 pr-specification-reviewer p=0.22105565799941315: Preserve and validate create-PR fallback issue evidence
#83928 pr-specification-reviewer p=0.20684433639934463: Require Bot account type for on.bots allowlist matches
#83512 pr-specification-reviewer p=0.22143925922350163: Persist threat detection results in unified sessions
#84613 test-quality-sentinel p=0.2902930788255606: Filter inherited credentials from sandboxed run steps
#84808 test-quality-sentinel p=0.07186321098335434: [test-parallel] Parallelize safe CLI session tests
#84779 test-quality-sentinel p=0.09926308163012482: [test-parallel] Parallelize safe CLI test subtests
#84754 test-quality-sentinel p=0.08134041937966816: [test-parallel] test: parallelize independent secret tests
#84610 test-quality-sentinel p=0.09434176679068156: [test-parallel] Parallelize safe tests in daily batch 413
#84253 test-quality-sentinel p=0.19137316604128152: Run the scooby-doo work queue pool every 1h
#84371 test-quality-sentinel p=0.2761088921183854: Fix same-file Copilot CLI staging on ARC/DinD
#84388 test-quality-sentinel p=0.26517207419687366: Avoid classifying model catalogue outages as unsupported models
#84396 test-quality-sentinel p=0.24038240088501442: [testify-expert] Improve Test Quality: cmd/gh-aw/argument_syntax_test.
#84417 test-quality-sentinel p=0.13661516273765215: Count passing runs graded quality NO as failures in adaptive routing
#84439 test-quality-sentinel p=0.06878646865851595: [test-parallel] test: parallelize safe remote workflow tests
#84445 test-quality-sentinel p=0.29147535329464963: [safeoutputs] Explain raw control characters in safeoutputs inline JSO
#84521 test-quality-sentinel p=0.06146337547693148: [test-parallel] Add parallelism to safe CLI tests
#84459 test-quality-sentinel p=0.12472538903796097: [test-parallel] [test] Parallelize safe Go tests in batch 411
#84147 test-quality-sentinel p=0.10097206405574409: [test-parallel] Parallelize safe outcome evaluation tests
#84076 test-quality-sentinel p=0.07573862524334538: [test-parallel] Parallelize independent parse command tests
#83974 test-quality-sentinel p=0.10021504746567622: [testify-expert] Improve Test Quality: pkg/agentdrain/anomaly_test.go
#84078 test-quality-sentinel p=0.26627821759526643: Warn or fail when enabling routing learning on pull_request triggers
#83990 test-quality-sentinel p=0.07704643024887553: [test-parallel] Parallelize safe CLI test subtests
#83906 test-quality-sentinel p=0.2065220441774399: Preserve and validate create-PR fallback issue evidence
#83927 test-quality-sentinel p=0.07564197753280906: [test-parallel] Parallelize independent CLI tests
#83920 test-quality-sentinel p=0.28967288469668856: Stage AWF reflect payload with symlink-safe I/O
#83757 test-quality-sentinel p=0.07328369352506685: [test-parallel] Parallelize independent outcome tests
#83708 test-quality-sentinel p=0.20064421080429953: Require the exact Decisions endpoint token in CI prompt tests
#83678 test-quality-sentinel p=0.22704387749851695: Write UK AI scan evidence to a private runner directory
#83687 test-quality-sentinel p=0.0866035496503268: [test-parallel] test: parallelize independent outcome subtest
#83550 test-quality-sentinel p=0.20826006284777418: Prefer the Responses API for MAI Code 2 in Copilot
#84924 design-decision-gate p=0.103444347676995: Isolate Python data-processing steps with step-level network deny-all
#84736 design-decision-gate p=0.10699124499663293: Add experimental issue artifact safe output
#84805 design-decision-gate p=0.15024664854393888: Publish unified agentic sessions as direct JSONL downloads
#84760 design-decision-gate p=0.18397890659054192: Fix timeout steering for sandbox runtimes
#84414 design-decision-gate p=0.03529758638861479: Support Azure workload identity for OTLP export
#84477 design-decision-gate p=0.11553384426512442: Add separate credentials for pull request caution reviews
#84099 design-decision-gate p=0.10160035280184235: Add advisory analyzer for exits after defer
#83875 design-decision-gate p=0.129448071127757: Add known-vulnerable-actions lint rule
#83891 design-decision-gate p=0.11403247070096328: [aw-lint-rule] Add hardcoded-container-credentials lint rule
#83873 design-decision-gate p=0.07427158772188644: Add impostor-commit lint rule for fork-network SHA pins
#83660 design-decision-gate p=0.07670196791143943: Record routing judge answers on adaptive routing runs
#83874 design-decision-gate p=0.22732746818578284: Add unpinned-package-exec lint rule
#83826 design-decision-gate p=0.05095063843536233: Preserve the repository host in feature checks
#83736 design-decision-gate p=0.05155708001800065: Reject dynamic secret names in Actions and AW lint
#83611 design-decision-gate p=0.12232230004570413: [lint-monster] Check parent-directory prefixes precisely

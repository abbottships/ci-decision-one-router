| workflow | PRs | ran today | useful | router runs | useful kept | useful missed | agent min saved |
|---|---|---|---|---|---|---|---|
| pr-code-quality-reviewer | 299 | 233 | 151 | 245 | 135 | 16 | 94 |
| ponytail-reviewer | 299 | 235 | 18 | 174 | 17 | 1 | 251 |
| mattpocock-skills-reviewer | 299 | 229 | 178 | 256 | 163 | 15 | 106 |
| pr-specification-reviewer | 299 | 137 | 35 | 172 | 33 | 2 | 120 |
| test-quality-sentinel | 299 | 250 | 74 | 202 | 69 | 5 | 229 |
| design-decision-gate | 299 | 26 | 17 | 105 | 14 | 3 | 13 |
| **all** | 1794 | 1110 | 473 | 1154 | 431 | 42 | 814 |

Router calls: 299, errors (failed open): 0
Latency p50 466 ms, p95 733 ms
Input tokens p50 6676; cost per PR at $0.1/M: $0.00084
Highest injection scores: #83728 0.17, #83525 0.18, #84736 0.30

Useful runs the router would have skipped:
#85054 pr-code-quality-reviewer p=0.02787189272920406: Complete missing package API documentation
#85046 pr-code-quality-reviewer p=0.05175704211983784: Make review-comment and milestone guidance discoverable
#84837 pr-code-quality-reviewer p=0.1375478104847455: Fix open Dependabot security alerts
#84822 pr-code-quality-reviewer p=0.030682706068891848: [awf-feature-surfacing] docs: surface Azure OTLP workload identity in 
#84739 pr-code-quality-reviewer p=0.01: Align specification docs with implementation
#84589 pr-code-quality-reviewer p=0.29968476616139705: [ca] chore: update Pi CLI to 1.7.0
#84609 pr-code-quality-reviewer p=0.05900741291434088: Clarify persona evaluation and recurring report guidance
#84253 pr-code-quality-reviewer p=0.19366995114441166: Run the scooby-doo work queue pool every 1h
#84395 pr-code-quality-reviewer p=0.019145992717840746: cracktro: add slide-patterns and data-stories skill references
#84454 pr-code-quality-reviewer p=0.03324890983892804: [awf-feature-surfacing] docs: surface recent AWF schema and compiler b
#84147 pr-code-quality-reviewer p=0.2618915349243796: [test-parallel] Parallelize safe outcome evaluation tests
#84047 pr-code-quality-reviewer p=0.18909233797028446: cracktro: link a High-priority Go Fan fix on the slide
#83903 pr-code-quality-reviewer p=0.01: Complete package specification API coverage
#83751 pr-code-quality-reviewer p=0.0311359938076698: [go-osv] docs: record Go dependency advisories without an eligible fix
#83659 pr-code-quality-reviewer p=0.25101572291499985: Bring PR Sous Chef’s instruction prefix under budget
#83651 pr-code-quality-reviewer p=0.06332926484325249: Clarify fork defaults and milestone-read availability
#83481 ponytail-reviewer p=0.2675483874504514: Track NaN guards by scope binding
#84822 mattpocock-skills-reviewer p=0.11133814434127813: [awf-feature-surfacing] docs: surface Azure OTLP workload identity in 
#84739 mattpocock-skills-reviewer p=0.2995784029861364: Align specification docs with implementation
#84755 mattpocock-skills-reviewer p=0.26955098249419956: Fix stale MCP access-control specification pin
#84367 mattpocock-skills-reviewer p=0.18178006571640382: Bump default firewall to v0.29.23
#84441 mattpocock-skills-reviewer p=0.15355100981646785: Update GitHub MCP access-control specification pin
#84454 mattpocock-skills-reviewer p=0.19869954213853833: [awf-feature-surfacing] docs: surface recent AWF schema and compiler b
#84526 mattpocock-skills-reviewer p=0.15346419831720806: chore: ignore .omp/ agent session state
#84121 mattpocock-skills-reviewer p=0.2204238327586451: [docs] Ignore specs in documentation unbloater
#84066 mattpocock-skills-reviewer p=0.14702884442612169: chore(workflows): enable adaptive routing observe on 5 workflows
#83751 mattpocock-skills-reviewer p=0.1811898319726304: [go-osv] docs: record Go dependency advisories without an eligible fix
#83728 mattpocock-skills-reviewer p=0.2519625090462806: Suppress RGS-018 for checksum-verified CycloneDX download
#83659 mattpocock-skills-reviewer p=0.2719614933153432: Bring PR Sous Chef’s instruction prefix under budget
#83651 mattpocock-skills-reviewer p=0.29379876773140284: Clarify fork defaults and milestone-read availability
#83527 mattpocock-skills-reviewer p=0.19794072220441702: Document GitHub App permissions for the conclusion job
#83507 mattpocock-skills-reviewer p=0.24389332843257175: [safeoutputs] Clarify inline JSON guidance: curly apostrophes become i
#84754 pr-specification-reviewer p=0.042109367295758204: [test-parallel] test: parallelize independent secret tests
#84167 pr-specification-reviewer p=0.04567847331211507: cracktro: add Sandboxed Steps slide
#84610 test-quality-sentinel p=0.27341789309430964: [test-parallel] Parallelize safe tests in daily batch 413
#84459 test-quality-sentinel p=0.15608197430890122: [test-parallel] [test] Parallelize safe Go tests in batch 411
#84147 test-quality-sentinel p=0.24512792950288112: [test-parallel] Parallelize safe outcome evaluation tests
#83927 test-quality-sentinel p=0.22773178197311542: [test-parallel] Parallelize independent CLI tests
#83757 test-quality-sentinel p=0.17975530164912848: [test-parallel] Parallelize independent outcome tests
#84760 design-decision-gate p=0.28159813777247905: Fix timeout steering for sandbox runtimes
#84099 design-decision-gate p=0.18470739211469758: Add advisory analyzer for exits after defer
#83826 design-decision-gate p=0.08451342089836002: Preserve the repository host in feature checks

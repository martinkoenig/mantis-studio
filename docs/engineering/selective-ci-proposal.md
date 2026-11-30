# When could a CI job be omitted?

**General selective CI remains a proposal.** For [Issue #110, scope 6](https://github.com/martinkoenig/mantis-studio/issues/110).
The shadow dependency decision still projects unconditional FULL with
`execution_authorized=false` and `closure_complete=false`. The owner-authorized
[narrow documentation exception](docs-only-ci.md) is implemented separately in
existing workflows. This broader proposal does not activate dependency-based
product omissions, change local-final qualification or replace protection rules.
The [collector reference](ci-shadow.md) describes the record-only analysis.

## Starting point and gaps

Baseline: `develop` at `264d79971bfc3f42f67cdb1a151b40e652a92c52`. [PR #136](https://github.com/martinkoenig/mantis-studio/pull/136) delivered pinned static inventory replay; [PR #143](https://github.com/martinkoenig/mantis-studio/pull/143) integrated screened observations into the existing five Architecture jobs. Its [independent verdict](https://github.com/martinkoenig/mantis-studio/issues/110#issuecomment-7161294396) covers only the record-only scope 4 slice. Neither the 17 candidate checks nor the 15 successful resulting-SHA checks qualify an omission.

| Original criterion | Evidence available | What would still be needed |
|---|---|---|
| 1. Dependencies | [Static policy](../../tools/ci_shadow_policy.py) traverses known reverse edges; [configured importer](../../tools/ci_shadow_configured.py) distinguishes listed CMake edges from inferred includes and CTest command matches. | Per configuration, account for generated Protobuf/QML/resources, conditional/public headers, runtime peers, plugins, fixtures and test commands. An absent edge is not proof of independence. |
| 2. Domains, risk, resources | Inventory records test IDs, domains, tiers, risk and profiles; broad path rules only expand. | Audit every applicable registration and non-CTest gate against real producers **and consumers**, including platform-specific negatives. A cheaper test is not a lower risk class. |
| 3. Decision | [Collector](../../tools/ci_shadow.py) checks Git identities and bounds the diff; [workflow observation](../../tools/ci_shadow_observation.py) separates event assertions from acquired facts. | Reconcile the complete per-event job universe with independently sourced run evidence. Five shadow profiles are not that universe. Hashes detect byte changes; shared-owner snapshots are not authentication or OS-enforced read-only reviewer isolation. That isolation remains missing. |
| 4. Shadow comparison | [Corpus replay](../../tools/ci_shadow_corpus.py) distinguishes diagnostic hits/misses from the FULL fallback. Workflow observations use no static inventory; shallow history may yield no acquired identities and a null tested commit. | Representative, independently adjudicated historical failures and seeded missing consumers, with actual full outcomes, by risk and platform. Historical causal recall, precision and cost benefit are unqualified. |
| 5. Local feedback | Separate [preset build directories](../../CMakePresets.json) exist; `shadow-feedback` is record-only. | Qualify incremental feedback against clean full runs, with uncontaminated inputs, actual wait/service costs and existing workload limits. No selected-only local final. |
| 6. Future CI policy | This paper design describes decision, comparison and recovery. | Independent design review is not an implementation trial, acceptance of whole #110, or owner authorization to change required checks. |

## What a future decision would have to explain

Start with the **full applicable set**, not with an empty list to fill from changed folders. Freeze the trusted policy/workflow revision, event, base/head commits and trees, tested checkout and parents, diff digest, completeness, status and both sides of each changed path. Pin inventory and configured producer inputs by source, toolchain, build mode, architecture and digest. Traverse changed input → generated/source target → reverse consumers → test, fixture and job. Record observed, inferred and unresolved edges separately. Use stable IDs and deterministic ordering. Keep private paths and raw diagnostics out of the public projection; retain reviewable evidence separately.

For each test/suite and platform record mode (feedback or final), domain, tier, highest applicable risk, edge provenance, **why included or why demonstrably unaffected**, and unknown/error reasons. An omission would require affirmative evidence for that candidate, not a label, a directory prefix, or the lack of a graph hit. Union all domains before deciding. Missing inventory, conflicting labels, parser failure, unsupported status, unknown consumer or evidence/version drift means FULL; if FULL cannot be verified, hold rather than pass.

**Paper dry-run: impact expectations.** The middle column describes candidates for future comparison, not executable selections. Today every row retains FULL. Examples follow the [Git/graph regressions](../../tests/ci/shadow_collection_test.py), the [tiny configured fixture](../../tests/ci/fixtures/shadow-configured/CMakeLists.txt) and the original issue's adversarial cases.

| Change or fault | Expected decision and counterexample to reject |
|---|---|
| Isolated ordinary Markdown vs. `AGENTS.md`, `BUILDING.md`, a binding ADR, or this proposal | Only proven non-semantic prose could yield docs/link checks alone in a future comparison (R3). `forced_kind` expands policy paths, including `docs/engineering/`; a `.md` suffix cannot waive a gate. |
| [Projects viewport](../../ui/projects/ProjectsViewport.qml), a daemon service, or both plus docs | QML needs Studio ON, Qt model/bridge and repeated UI routes on both native architectures. Daemon-only needs real consumer/contract smoke, not just daemon unit tests. Mixed changes take the union; a shared Qt model crosses the boundary. R2 becomes R1 for critical ownership/thread affinity. |
| A private implementation-only edit vs. its public header | Only a proven closed implementation could narrow to its target, reverse consumers and associated tests on every applicable platform. If it also feeds an installed client, a generator or a runtime-loaded plugin, include that boundary; unresolved edges force FULL. |
| A shared header, [wire schema](../../protocol/protobuf/mantis.proto), public Plugin ABI or Client SDK | Follow all transitive producers/consumers, generated bindings, standalone installed plugin consumer, client/daemon, Python control and installed artifacts where implicated. Keep ON/OFF separation, both native architectures and applicable sanitizer/ABI negatives; one Linux mode cannot stand in for another. Default FULL across these boundaries. |
| Acquisition/recorder/LOSSLESS, storage/replay, calibration/provenance, cancellation, timing or security | R1: expand to full coverage, including applicable durability/recovery, backpressure, teardown, sanitizer/detector and integrity negatives. Preserve separate performance, physical/HIL, non-Linux and security evidence when required; Linux CI cannot establish those properties. |
| New/deleted/renamed file, gitlink, changed generator/toolchain, workflow, test inventory or selector; truncated diff or invalid manifest | Both ends matter. Changed build/control inputs may redefine the very tests or checks enumerated. Invalid, shallow, stale, unsupported or ambiguous inputs → FULL from trusted baseline, never an empty success or execution of supplied commands. |
| Remove configured dependency edges to `core` in the fixture | `test_corpus_dropped_real_edge_miss_is_not_hidden_by_full` expects diagnostic MISS for `app-contract`, even when the FULL projection includes it. Restoring the pinned inputs restores HIT. A FULL hit must not erase a false negative. |

**Three different decisions.** Developer feedback could eventually prioritize an incremental target and scoped CTests in a worktree-owned build directory keyed to the exact configuration/toolchain; cold-compare against full results and invalidate stale cache/generated inputs. Label output partial; keep sanitizer and QoS-critical failures visible. No extra native lease follows. Local **final** still follows [CONTRIBUTING](../../CONTRIBUTING.md), [BUILDING](../../BUILDING.md), [test-quality](test-quality.md) and [ADR-033](../adr/033-reliability-performance-release-gates.md): all applicable configured suites, Studio ON/OFF, sanitizer/LSan, UI repeats, negatives and performance evidence. Protected/PR CI independently validates the actual checkout. None of these three proves either of the other two.

## Exact CI inventory before considering any replacement

At the baseline, these are the displayed check names, not test labels. PR and push below mean `pull_request` and push to `develop`, `main` or `integration/**` respectively. Derive applicability anew from the reviewed workflows, event and effective branch rules on any future revision; do not hard-code a passing count.

| Workflow source | Applicable check identities | Event |
|---|---|---|
| [architecture](../../.github/workflows/build.yml) | `linux (ubuntu-24.04, ON)`, `linux (ubuntu-24.04, OFF)`, `linux (ubuntu-24.04-arm, ON)`, `linux (ubuntu-24.04-arm, OFF)`, `sanitizers` | PR + push |
| [python-control](../../.github/workflows/python-control.yml) | `Python control (ubuntu-24.04)`, `Python control (ubuntu-24.04-arm)` | PR + push |
| [standalone-plugin-sdk](../../.github/workflows/standalone-plugin-sdk.yml) | `installed-sdk (ubuntu-24.04)`, `installed-sdk (ubuntu-24.04-arm)` | PR + push |
| [python-sdk-artifacts](../../.github/workflows/python-sdk.yml) | `python-artifacts (3.10)`, `python-artifacts (3.11)`, `python-artifacts (3.12)`, `python-artifacts (3.13)`, `python-artifacts (3.14)`, `python-artifacts (3.12) (native ARM64)` | PR + push |
| [configured-toolchain](../../.github/workflows/toolchain-provenance.yml) | `configured-toolchain (ubuntu-24.04)`, `configured-toolchain (ubuntu-24.04-arm)` | PR; also manual, **not push** |

The develop ruleset binds the first five names to GitHub Actions (integration ID `15368`); they are not a replacement for all 17 PR / 15 push gates above. The existing path-scoped [agent-efficiency](../../.github/workflows/agent-efficiency.yml) `analyzer` is **additional when its own paths match**, not a universal required context. A job name alone does not prove its work: inspect actual executions, registrations, ON UI repetitions, strict sanitizer and detector controls, installed-daemon SDK checks within Architecture, and auxiliary job steps/artifacts. An observation upload is not a test result.

## Optional aggregate: evidence first, status second

A possible stable context name is `CI integrity` (proposed, **does not exist here**). Initially it would report alongside the full jobs, without being required. Its trusted definition would run on every applicable event, without path filters, even after a dependency fails. It would compare an independently derived expected set to provider run/job identities and execution evidence, **not** count green names or trust an in-PR manifest. A mandatory check may not omit itself. If an explicitly approved future policy ever permitted omission, distinguish “not required for this decision” with its reviewed proof from “ran and passed”; that exception could never satisfy a still-required or full-integrity job.

Bind repository, workflow revision, producer app, event/ref, candidate, tested tree/SHA, run and attempt per job. For PRs bind base and PR head to the tested merge's ordered parents; do not compare only the head ref. Fork code and its artifacts remain untrusted: read-only PR evaluation, no secrets, writes, privileged checkout/execution or trusted cache publication. Recompute expectations from trusted inputs. For protected pushes bind the actual `before` and resulting SHA, not a prior PR run or an assumed first parent. A manual observation is unsupported/FULL, not proof for either event.

| Child evidence (paper dry-run) | What the aggregate should report if it runs |
|---|---|
| Every applicable job actually executed its obligations successfully for the matched identity | Success only for that event/decision. Record what ran and any separately authorized non-applicability. No release or merge authority. |
| Job missing, queued or pending, including a filtered-out required workflow | Not ready; wait only until a bounded deadline, then fail/hold with missing identities. If the aggregate itself never reports, protection must still block. |
| Failed, timed out, cancelled/superseded, skipped, neutral, unknown conclusion, or green wrapper around skipped required steps | Not success. Report the exact job/step and cause or unknown; require actual coverage on the current identity. Never substitute an older successful attempt for the failed one. |
| Five protected checks green but ARM artifact absent; duplicate name from another app; fork reports green on head, not tested merge | Reject incomplete or mismatched evidence. Neither a name collision nor an artifact assertion can satisfy the missing execution. |
| Configured-toolchain absent on a develop push vs. absent on a PR | Source-defined non-applicability on push, missing obligation on PR. Never copy a PR success into the push set or wait for a push job the workflow cannot emit. |

**Who verifies the aggregate itself?** [GitHub's required-check rule](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches#require-status-checks-before-merging) accepts successful, skipped and neutral conclusions. Selecting the expected app identifies the publisher; it does not pin a workflow definition or require that the comparison ran. An always-running design is an intent, not enforcement.

For the proposed policy, the expected reporter (repository, app, workflow path and reviewed immutable revision) must come from outside the candidate's control. Independently match it to provider records for the actual run and attempt on the tested identity. Require evidence that the comparison step ran against the complete child set and that the aggregate itself concluded `success`; neither a PR-supplied receipt nor the reporter's display name proves this. No independent means of enforcing these conditions at merge is established here. **Until one is demonstrated, retain the original requirements and full jobs; do not replace them with the aggregate.**

| Aggregate's own result (paper cases; same expected name and app) | GitHub context requirement alone | Proposed policy |
|---|---|---|
| Aggregate skipped or neutral, even with all children green | Either conclusion can satisfy the requirement. | HOLD in both cases: no verified successful comparison. |
| Success from a different workflow or an unreviewed revision | A matching context from the expected app can satisfy it. | HOLD: publisher matches, definition does not. |
| Reviewed reporter verified on this tested revision and attempt; comparison actually ran, verified all required child work and succeeded | Success satisfies this context. | Comparison satisfied for this event only; other gates still apply. |

## Evidence to change the answer, and how to restore FULL

1. **Compare before omitting.** Keep every full run. Freeze each hypothetical plan *before* examining results. Pair it with actual same-input full outcomes, separating historical adjudicated source/test failures, infrastructure or unknown causes, controlled seeds and caller assertions. Sample across domains, risk, platforms, mixed changes and failures rather than only recent greens. Compare predicted tests with independently labelled necessary tests per profile: report missed necessary tests (false negatives), recall and precision with denominators and unknown/unlabelled counts. No labels means unknown, not 100%. Require independently chosen missing-edge seeds to produce the intended miss and exact restoration; investigate every miss, never average away an R1 miss. Estimate runner minutes separately from measured end-to-end time and local queue/service costs; no speedup is established here.
2. **Keep a full comparison after any future change.** Run an unfiltered full matrix on scheduled pinned revisions, at integration/release cuts before proceeding, and on each actual protected postmerge SHA. Include configured-toolchain via its supported manual/full equivalent at cuts, not as a fictional push context. Compare actual failures with frozen plans; retain run/attempt, exact inputs, logs and mismatches. An unqualified resulting SHA stays unqualified. A nightly green cannot repair a missing PR check or authorize release.
3. **Dry-run the transition with the original checks intact.** Before any activation, independent source/test and design review would have to qualify closure, historical/seeded recall, trusted provenance and feedback boundaries. The repository owner would have to approve the exact eligible scope, evidence thresholds, full-run cadence, timeout, rollback owner and any deliberate binding-doc or ruleset change. Rehearse names, app bindings, triggers, stale base, fork, cancellation, rename and absent-context behavior without changing live requirements. Exercise both old and proposed reporting paths side by side on real events, including deliberate missing coverage.

   With all original checks intact, rehearse the aggregate's own skipped and neutral results separately, same-app success from the wrong definition, and genuine success from the reviewed definition. Record the provider conclusion and the independently enforced outcome for each: the negative cases must actually block admission, not just log a warning; the control must satisfy this obligation. If that distinction cannot be enforced, stop here. Before any approved switch, record both sets of context/app bindings and confirm the new reporter exists on current open PRs. Require it **alongside** the old checks while all still run. Only an explicit owner decision could then replace specific bindings and permit named omissions. Do not stop emitting a context while a rule still requires it. Paper examples are not that rehearsal.
4. **Rollback order matters.** On a miss, stale policy, missing report, workflow/ruleset drift or integrity failure, stop selective admission and hold affected merges/cuts. Restore unconditional full execution first; keep every currently required context reporting truthfully, including the aggregate if ever required. Requalify affected candidates and resulting revisions on their actual identities, preserving failures. Verify the original named full jobs are present, actually ran and are app-bound before an authorized owner restores/verifies the original requirements. Only then retire a replacement context. Never delete a required reporter first, synthesize a green skipped job, bypass protection or treat rollback as proof for an earlier gap.

## Owner-authorized documentation exception

The [conditional documentation contract](docs-only-ci.md) is implemented across
existing product workflows for a small audited allowlist on develop events.
Existing check names remain; verified documentation reports product NOT_REQUIRED,
not product PASS. Product/unknown/main/release/manual contexts retain FULL, and
missing/failed evidence blocks omissions. No aggregate/protection replacement,
product dependency-closure selection, or PR-to-postmerge product evidence reuse
is active. The broader qualification and controller-verification criteria above
remain applicable; this exception does not qualify general selective feedback.

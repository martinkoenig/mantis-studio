# Record-only full-outcome feedback comparison

Refs #110. The companion [`ci_shadow_feedback.py`](../../tools/ci_shadow_feedback.py)
joins the existing source-bound [corpus replay](ci-shadow.md#pinned-impact-corpus-replay-opt-in-record-only)
to original CTest outcomes. It is not a classifier, scheduler or executor. FULL
remains unconditional in this comparison. The separate
[documentation workflow exception](docs-only-ci.md) does not consume this comparison
as execution authority. No input command or URI runs.

## Interface and evidence contract

```sh
python3 -B tools/ci_shadow_feedback.py --evidence PRIVATE_EVIDENCE.json \
  --evidence-sha256 EVIDENCE_SHA256
```

Input `ci110-feedback-evidence-v1` has exactly `schema` and `cases` (one to eight).
Every file reference is exactly `{ "path": RELATIVE_FILE, "sha256": SHA256 }`.
Every feedback reference, including expectation basis and provider records, is
relative to the top-level evidence directory. The selected corpus case's
references instead retain their original corpus-relative names.

Each case has exactly:

- `id`: unique bounded label; `context`: the unchanged corpus context fields
  (`event`, `ref`, `identities`, `tested_commit`, `configuration`, `generator`,
  `configured_manifest_sha256`, `test_inventory_sha256`). Bind base, head and,
  for a PR, the actual tested merge and its ordered parents. Never substitute PR
  head for tested merge. Commit/tree/parent syntax is checked; replay does not
  fetch Git objects or authenticate the original provider event.
- `profile`: one of `x86_64-on`, `x86_64-off`, `aarch64-on`, `aarch64-off`,
  `x86_64-san`; `phase`: `full-ctest` or `ui-repeat-1` through `ui-repeat-3`.
- `plan`: reference to the original impact corpus v1/v2; `plan_case_id`: the
  unique selected case; `unavailable_plan`: null. Replay reconstructs the
  **entire** saved collector decision and configured diagnostic through the
  unchanged corpus/importer/policy functions. Serialized impacted IDs are not
  trusted as the answer. This first supported configured lane is ordinary native
  Linux x86_64 Studio OFF/testing ON Debug, single-config Ninja. The accepted
  native interpreter/cache/system verifier binds that lane; declared sanitizer
  ON cannot be relabelled ordinary OFF. This is not compiler/runtime attestation.
- Alternatively, `plan` and `plan_case_id` are null and `unavailable_plan` pins
  the original observation or exclusion basis. Both configured digests in
  `context` must then be null. This is **unavailable historical configured
  evidence**, not an empty plan or a diagnostic MISS. No configured inventory,
  selected tests, recall, precision or selective cost is invented.
- `outcomes`: reference to an original console or full original timestamped
  GitHub job log; `receipt`: reference to the binding below; `expectation`:
  reference to the independently specified expectation below.

`ci110-full-outcome-receipt-v1` has exactly `schema`, `context`, `profile`,
`phase`, `outcomes_sha256`, `line_range`, `hosted`. The three binding fields must
match the case canonically; `outcomes_sha256` must match its independent pin.
`line_range` is an inclusive one-based span in the **unchanged original file**,
containing exactly one complete supported invocation. Preserve its extraction
provenance, original source records and any excluded phases privately.

`hosted` is null for caller-owned local/controlled evidence. For actual supported
hosted evidence it has exactly `repository`, `workflow_revision`, `run_id`,
`run_attempt`, `job_id`, `step_number`, `run`, `jobs`. IDs are positive integers;
`run` and `jobs` pin original provider run and attempt-specific jobs responses.
The supported repository is `martinkoenig/mantis-studio`, workflow
`.github/workflows/build.yml`, **push** event, Debug/Ninja ON/OFF Architecture
lane. Revision equals the tested source; provider branch, SHA, run, attempt,
unique job/profile and completed step must agree. The original log's job name,
checkout SHA and exact supported configure command are checked; every selected
line's timestamp must lie in that step's recorded bounds. Unsupported command
shapes and hosted PR/sanitizer formats reject rather than guess. Hash/context
consistency is not provider authentication, an authenticated configured capture,
or proof against a hostile evidence author/host.

`ci110-feedback-expectation-v1` has exactly `schema`, `context`, `profile`,
`phase`, `kind`, `necessary_test_ids`, `basis`. The binding matches the case;
`basis` pins the independent source/adjudication material. Test IDs are unique
registered names when the configured inventory is available, or null for unknown.
Keep the existing kinds separate: `controlled-fixture`, `causally-adjudicated`,
`caller-assertion`, `historical-unadjudicated`. Even an adjudication label is
caller-supplied: the tool does not authenticate an independent review. A failed
CI test alone never establishes that this change caused it. Do not derive labels
from the planner or reclassify synthetic examples as history.

### Supported original outcomes

The console parser accepts one serial CTest invocation with unique numbered
`n/N Test #k: NAME ... STATUS DURATION sec` rows, its consistent pass/fail summary
and `Total Test time (real)` record. Ordinal and CTest test number are distinct.
Passed, failed, timeout, common exception/abort, skipped and not-run states remain
separate. Negative/nonfinite/unsupported times, missing/duplicate rows, conflicting
summaries and unknown result shapes reject the whole input, with no partial cases.

An original `ctest --repeat until-fail:3` console contains additional unnumbered
executions. Those are explicitly **unsupported/rejected**, never silently ignored
or deduplicated into ten final rows. Retain that original phase separately. A
separately recorded single UI invocation can carry its own phase, but cannot
satisfy the full first pass. No repeated-phase elapsed time is apportioned from a
combined total. Other XML/console versions are not implicitly supported.

### Meaning of the output

Canonical `ci110-feedback-comparison-v1` has bounded sorted cases. As with the
existing corpus CLI, exit zero means evidence was emitted; inspect `status`,
`errors`, reasons and case completeness. Rejected inputs have no partial cases.
`comparison_complete` / `full_execution_complete` mean only a consistent join of
the entire supplied registered first-pass inventory with passed/failed outcomes.
They can be true for a failed suite or diagnostic MISS: neither means PASS,
closure, independent acceptance or admission. Missing, skipped, not-run and
unavailable registrations cannot produce that complete join.

- `diagnostic` reports hits, misses, selections beyond the positive labels,
  denominators and unlabelled counts. Recall is overlap against that case's
  nonempty labelled expectation, **not historical causal recall**. Unknown/empty
  labels and historical-unadjudicated observations have UNKNOWN recall. Precision
  stays UNKNOWN: positive labels do not supply an exhaustive negative population.
  Extra selections are not automatically false positives. A MISS remains visible
  even when FULL includes the necessary identifier or it actually passed.
- `necessary_outcomes` reports the outcomes of the supplied labels (including
  unadjudicated observations), not proof of their causal necessity. Kinds are not
  pooled. Registered, passed/failed, skipped/not-run and absent IDs are separate;
  unavailable registration counts and absence stay UNKNOWN.
- `recorded_elapsed_seconds` is the original invocation's CTest wall record.
  `recorded_service_sum_seconds` sums **all reported per-test durations**, including
  skips; rounding and framework overhead can differ from wall. Skips do not prove
  their command executed. `recorded_labelled_service_sum_seconds` is the reported
  duration sum for the supplied labels, not a measured selective run.
- `counterfactual_plan_service_seconds` and first-failure service prefix restrict
  the original order to the diagnostic IDs only, and require every such ID to
  have a passed/failed duration. All-green gives `NONE-OBSERVED`, not a useful
  failure. The failure is observed, not change-causal. An empty diagnostic set's
  zero service sum is not permission to omit FULL. These are not measured
  selective wall time, scheduling optimization, feedback latency or speedup.
  Queue/wait, measured selective wall and speedup remain UNKNOWN: this format has
  no independent queue clocks or matched selective execution.

The existing Snapshot enforces the original regular-file/no-symlink, SHA, 8192
file, 2 MB per-file, 16 MB aggregate and final whole-input recheck bounds. The
existing owned worker supplies the five-second command and 2 MB output bounds,
with bounded retirement. Imports are inert. Outputs omit raw logs, commands,
absolute producer roots and parser exceptions. Screen before publishing. Shared
snapshots are not OS-enforced read-only isolation.

## Original project evidence: useful results and explicit gaps

Case selection, source-based expectation rules and the unrelated boundary were
fixed before inspecting the original planner artifacts. The explicit 2/33-name
lists were expanded from the frozen CMake declarations and pinned before the
comparison, not inferred from planner IDs or green outcomes. They are new caller
assertions, not pre-existing historical adjudications. No CI was started or rerun
and no product was built for this comparison. The original protected push source,
provider records and full logs
were retained; #179's log reuses prior qualified integration evidence. These are
native x86_64 stock hosted CI observations with compiler caching and uncontrolled
OS/upstream/cache state, **not a paired performance experiment**.

| Original source / Architecture attempt 1 | First-pass outcomes | Predeclared positive labels / actual outcomes | CTest wall (s) | All reported durations (s) | Labelled durations (s) |
|---|---:|---|---:|---:|---:|
| [#179 merge `794d670b`](https://github.com/martinkoenig/mantis-studio/commit/794d670bd1c93e40bcc4958037986a317bda7441), [run 46170521215, job 141057663707](https://github.com/martinkoenig/mantis-studio/actions/runs/46170521215/job/141057663707), Studio OFF | 181 passed | `ci-shadow-collection`, `ci-shadow-resources`: 2 passed | 369.29 | 369.06 | 34.96 |
| [#181 merge `b1809d32`](https://github.com/martinkoenig/mantis-studio/commit/b1809d327e4888d7308c63b884706ca67810090f), [run 46197439854, job 141141726980](https://github.com/martinkoenig/mantis-studio/actions/runs/46197439854/job/141141726980), Studio ON | 224 passed | 33 Scan/Devices/Projects/Home/UI-M0 consumer registrations: 33 passed | 605.84 | 605.72 | 303.60 |

The labels are **caller assertions from the actual changed source and test
declarations**, not independently adjudicated historical failures. The second
case is a real multi-consumer CMake/bridge ownership change, not another seeded
edge. `frozen-l2-catalog` is the predeclared unrelated consumer boundary and passed
in both full invocations; its diagnostic relation is UNKNOWN, not a true-negative
or permission to omit it. The two rows are different sources/profiles and must
not be compared as before/after speedup or pooled into recall.

**Both real diagnostic comparisons are UNKNOWN, not HIT or MISS.** Their original
workflow observations report shallow acquisition and unconditional FULL, with no
checked source identities or configured inventory. Original hosted File API/cache/
CTest registration closures were not retained. The earlier #37/#107 evidence
likewise distinguishes local reconstruction/static declarations from missing
original hosted configured context. Configure-only #110/#179 evidence does not
prove execution at its source; new local metadata cannot reconstruct old hosted
history. The new tool therefore retains original observations as unavailable-plan
basis, reports actual named outcomes/cost, and leaves both complete-join flags
false. This is a demonstrated source-evidence limit, not a product diagnostic miss.

The ON job's separate original threefold UI invocation contains 30 executions of
10 names and a combined 319.46 s wall record. Its real CLI control rejects with
`feedback-unsupported-or-repeated-ui-results`; it is not pooled with 224 first-pass
outcomes or treated as ten extra executions. Earlier #179 previous-head failure
records remain source-distinct exclusions, not retrospectively repaired by these
greens. Every #183/#176 original, retry and calibration job is excluded entirely.

The private capsule retains originals, source/CI receipts, the frozen selection,
extraction scripts, exact reference pins, real CLI outputs and first failures.
Controlled fixture coverage exercises the fully source-bound join, a dropped
consumer MISS despite FULL, all label kinds, wrong source/merge/profile/attempt,
changed outcome/timing, absent/duplicate results, skip/crash states, malformed
clocks, read-only/import/no-execution and exact restoration. Weakening the actual
historical-label metric guard produced the intended `HIT != UNKNOWN` failure;
restoring exact source recovered GREEN. These controls are not historical data.

**Finite decision:** measured selective benefit, representative causal recall,
precision and first-useful-failure improvement are UNKNOWN. This evidence does
not justify a selective rollout or another edge-by-edge campaign. Broader
configured/runtime completeness, representative independently adjudicated
history, measured local feedback and OS-enforced isolation remain open. Full CI,
independent review and all existing holds remain unchanged; this report does not
complete #110.

## Portable controlled feedback regressions

The tiny configured producer remains native and sealed. Feedback positives derive
only its two CMake processor metadata fields as an explicitly labelled x86_64
**metadata-only controlled input** and repin that file and configured manifest.
This is parser/replay evidence, never native x86_64 execution or hosted capture.
Current graph mutations (including dropped consumers), sanitizer cache treatments,
reference roots and independent pins remain part of the input. Test-owned
mutations restore exact original bytes on cleanup, including assertion unwind;
the original prepared receipt is never relabelled or silently rebuilt.

The unmodified native input traverses the production comparison separately:
unsupported native architectures must reject with no partial cases. A coherent
controlled aarch64 input must also reject on x86_64. The accepted calibration
verifier and supported production lane are unchanged. Positive assertions check
status and case completeness before indexing, preserving the initiating rejection
as the diagnostic. Fresh hosted native ARM64 ON/OFF qualification is still required.

# Conditional documentation CI

Refs [#110](https://github.com/martinkoenig/mantis-studio/issues/110) and
[PR #185](https://github.com/martinkoenig/mantis-studio/pull/185).
The owner authorized this narrow documentation exception. It is implemented in
all five product workflows, without changing protections or required check names.
It does not activate general selective product testing or PR-to-postmerge product
result reuse. The [broader selective-CI criteria](selective-ci-proposal.md) remain
unqualified.

## Decision and execution

For PRs **targeting develop** and develop pushes, only a complete, identity-verified
delta of eligible ordinary documentation modifications with passing committed-blob
validation can select DOCS_ONLY. All other deltas select FULL or block if identity
cannot be established. Main/release targets, other branches and manual product
qualification retain FULL. A docs decision authorizes no product execution: every
product-only dependency install, interpreter setup, compiler/cache action,
CMake/build/CTest, sanitizer/detector, SDK/Python qualification, diagnostic and
product artifact step is guarded. No product outputs are uploaded for DOCS_ONLY.
Lightweight Python/Git policy, validation, focused tests and qualification receipts
still execute. There is no workflow-level filter or intentionally skipped native
matrix job.

The required Actions contexts remain exactly `linux (ubuntu-24.04, ON)`,
`linux (ubuntu-24.04, OFF)`, `linux (ubuntu-24.04-arm, ON)`,
`linux (ubuntu-24.04-arm, OFF)` and `sanitizers`, with the owner's supplied ruleset
bindings to GitHub Actions integration 15368. The empty classic protection-context
list does not remove those ruleset requirements. Successful documentation jobs
report **product NOT_REQUIRED**, never executed product success.

Each job checks out full history with unpersisted credentials, classifies its own
actual event/checkout, then runs the unchanged FULL payloads only when no docs
exemption was granted. No `needs` chain can suppress required contexts. A failed
policy step blocks the job; it cannot grant an exemption. Final `always()` checks
recompute policy/validation, verify source/run/attempt state and inspect actual
step outcomes. Missing, unexpectedly skipped, cancelled or failed mandatory FULL
work cannot become EXECUTED_SUCCESS. Optional cache publication is distinct from
product coverage. Receipt upload runs after verification and cannot repair a
failed result; provider job failure or missing artifacts still blocks acceptance.

The live source defines 17 ordinary PR job/profile instances and 15 develop-push
instances: five Architecture, two Python-control, six Python-artifact, two
standalone SDK, and two configured-toolchain instances on PR/manual only. Those
are applicability observations, not a permanent passing-count rule. The existing
agent-efficiency `analyzer` applies additionally only to its four original tooling
path patterns. None of the eligible paths matches them. No extra documentation
workflow is necessary: existing named jobs produce the documentation results.

## Git acquisition and local interface

```sh
python3 -B tests/ci/docs_ci_test.py
python3 -B tests/ci/qualification_test.py
python3 -B tests/ci/docs_workflow_test.py
python3 -B tools/ci_docs.py --repository . --event pull_request \
  --ref refs/pull/185/merge --base BASE_SHA --head PR_HEAD_SHA --merge TESTED_MERGE_SHA \
  --target-branch develop --repository-identity martinkoenig/mantis-studio --validate
```

The first two test families use only stdlib/Python and disposable local Git
histories. Structural workflow tests use already available PyYAML in local/FULL
controls; documentation execution does not install it or any product dependency.
`ci_qualification.py start` / `finish` are the workflow entrypoints. Event values
enter through environment as data, never expression interpolation into shell.
The provider repository and PR base repository must match GITHUB_REPOSITORY;
PR target must match GITHUB_BASE_REF. The controller authenticates provider data.

`mantis-docs-policy-v2` / `audited-documentation-v2` remains separate from the
unchanged static/configured shadow analyzers. Complete raw NUL-delimited Git
records bind status, modes, object IDs, both rename endpoints, commits/trees and
ordered parents. PR comparison is base to the actual tested two-parent merge,
with parents exactly `[event base, PR head]`; branch head alone is insufficient.
Push comparison is the entire event before/after range, with supported forward
ancestry and the actual after checkout/ref. Missing/zero/unavailable bases,
shallow/incomplete history, changed refs/checkouts, malformed/truncated records,
force pushes and empty deltas cannot grant an exemption. Checkout fetch obtains
history; the classifier itself is offline/read-only and never substitutes a tip.

Existing LocalGit process containment/configuration/replacement/hook/external
diff/textconv/lazy-fetch/transport protections remain intact. Bounds include
five seconds per Git command, bounded owned-child cleanup, 1 MiB raw diff/history,
4096 entries and 64 KiB commit headers. Only existing `100644` blob modifications
at exact reviewed paths are eligible. Add/delete/rename/copy/type/mode changes,
symlinks, gitlinks, executable/resource-like files and unknown paths stay FULL.

## Exact reviewed paths and consumers

Audit endpoints are incorporated develop
`66fa757ca8978a20e87b39d1c8da3ba55fa7b684` and continuation baseline
`ee98dd2c0dc233afe7e02ab7d65f2748635e23d1`, followed by the candidate. Review
covers tracked CMake/install/generation, manifests/backend/package inputs,
qualification inventories, all workflows and their executable consumers, plus
instruction-reference/adoption tests. Paths are not admitted by suffix or prefix.

| Exact path | Consumer rationale |
| --- | --- |
| `docs/protocol/README.md` | Human protocol guide; generated wire inputs are `protocol/protobuf/mantis.proto`, not this README. Navigation links do not execute or adopt worker instructions. |
| `docs/adr/015-canonical-geometry-uses-millimeters-and-right-handed-coordinates.md` | Accepted geometry decision prose; no build/package/qualification input reads its contents. Architectural review remains required for contract changes. |
| `docs/engineering/apt-dependency-phase-evidence.md` | Historical APT observations, not dependency installation policy. |
| `docs/engineering/studio-bridge-build-baseline.md` | Historical configured compilation observation. |
| `docs/engineering/studio-app-bridge-pair.md` | Historical bridge comparison and exclusions. |
| `docs/engineering/project-capabilities-startup.md` | Historical bounded investigation; #176 remains unresolved. |

ADR-015 and the protocol README appear in the historical SOURCE_SHA256SUMS
inventory; no tracked executable consumer of that inventory was found at either
endpoint. Instruction tests distinguish ordinary navigation from explicit
`worker-instruction` adoption. The admitted README/ADR are outside the adopted
worker closure and product/package input sets. Their links are validated as prose;
this does not approve changed architecture or alter worker instructions.

`docs/README.md` was considered but is not admitted: its current link to
CONTRIBUTING's absent `required-checks` anchor fails an honest anchor audit.
No source document was edited to manufacture eligibility. Root README and all
other ADRs remain unaudited/FULL. `sdk/python/README.md` is embedded by
pyproject/backend SOURCE_FILES/MANIFEST; `docs/client-sdk/README.md` is captured by
Python-control qualification. Both remain FULL. AGENTS/BUILDING/CONTRIBUTING/
ROADMAP, worker/policy instructions, classifier/validator/receipt definitions,
workflows, build/test/fixture/toolchain/schema/package/resource inputs and unknown
Markdown are FULL. Future machine/package/normative adoption requires policy
reassessment; changing the adoption point already makes that candidate FULL.

## Validation scope

Validation reads actual committed blobs and exact literal `ls-tree` entries,
never dirty worktree contents. Eligible changes require UTF-8/text integrity,
no CR/control characters except LF/tab, a final newline, no trailing whitespace,
no conflict markers and balanced backtick/tilde fences. Code is never executed.

Supported links are single-line inline `[label](destination)` including images,
without nested/escaped labels, titles, whitespace or nested parentheses in the
destination. Single-backtick inline spans (including adjacent-line continuations) and fenced
code are outside link checking;
unsupported/unclosed inline spans fail explicitly. Lines are bounded to 8192
characters before syntax scanning. HTTP(S)/mailto targets
are counted, never fetched. Supported local destinations are ASCII relative file
paths using letters, digits, `_./-`, resolving `..` only inside the committed tree;
they must identify ordinary blobs. Directories, symlinks/gitlinks/ancestors,
outside-tree destinations, anchors, queries, percent escapes, reference links and
HTML a/img syntax fail explicitly. Bare URLs and shortcut bracket text are outside
this subset. The admitted README and ADR need no anchor syntax; this is not a full
Markdown/anchor/external-link audit. Per-document limit 256 KiB; aggregate 1 MiB;
at most 256 links. Invalid documentation blocks qualification rather than passing
an exemption. FULL inputs report validation not-applicable, not documentation PASS.

## Receipt and controller consumer contract

The stable schema is **mantis-ci-qualification-v1**. See
[JSON Schema](ci-qualification-v1.schema.json) and the concrete controlled examples
[DOCS_ONLY](../../tests/fixtures/ci/qualification-docs.json) and
[FULL](../../tests/fixtures/ci/qualification-full.json). Examples are test data,
not hosted receipts or authorization. The schema checks structure; runtime and
controller verification enforce source identity, eligibility and actual execution. No commands, raw logs, secrets or absolute
paths are included. Policy digest hashes the committed, byte-matched source pins
for ci_docs, ci_qualification, ci_shadow and ci_shadow_policy; it is integrity,
not a signature or proof of trusted authorship.

Every job uploads exactly `qualification.json` from `build/ci-qualification/` as
one `actions/upload-artifact@v4` artifact, retained 14 days:

| Job/profile | Exact artifact name |
| --- | --- |
| Architecture native | `ci-qualification-v1-architecture-RUNNER-STUDIO-attempt-ATTEMPT` |
| Sanitizers | `ci-qualification-v1-architecture-sanitizers-attempt-ATTEMPT` |
| Python control | `ci-qualification-v1-python-control-RUNNER-attempt-ATTEMPT` |
| Python artifacts | `ci-qualification-v1-python-artifacts-PYTHON-MACHINE-attempt-ATTEMPT` |
| Standalone SDK | `ci-qualification-v1-standalone-sdk-RUNNER-attempt-ATTEMPT` |
| Configured toolchain | `ci-qualification-v1-configured-toolchain-RUNNER-attempt-ATTEMPT` |

RUNNER/STUDIO/PYTHON/MACHINE are exact existing matrix values; ATTEMPT is
the provider run attempt. Keeping attempt in the artifact name preserves failed
attempt evidence instead of overwriting it. Each summary/stdout
contains the machine marker `MANTIS_CI_QUALIFICATION_V1` and result. The JSON binds
repository, workflow path/source revision/ref, run ID/attempt, event/ref/target,
job/profile/check name, tested commit/tree/parents, event base/head identities,
raw diff digest/endpoints/count/complete entries, reasons, documentation validation
and obligation IDs with requirement/outcome/conclusion. Product results:

- NOT_REQUIRED: only verified eligible develop documentation, passing validation,
  successful policy controls and every product step observed deliberately skipped.
  It is not product PASS.
- EXECUTED_SUCCESS: FULL with every applicable mandatory product step actually
  successful. Unexpected skip/missing/failed/cancelled work cannot qualify.
- FAILED/BLOCKED: failed execution, invalid/missing state or unmet obligations.
  Later reporting/artifact success never upgrades it.

Unsupported manual events may execute FULL successfully with `diff.complete=false`
and explicit unsupported-event reason: no documentation omission is permitted.
On supported events, incomplete acquisition blocks. If identity setup itself
fails, emit BLOCKED with null context/policy/diff instead of fabricated provenance;
that is diagnostic failure data, never usable qualification evidence. Bounded
step-outcome input rejects duplicate JSON fields, suppressed failures and invalid
statuses. Start/finish state must match fresh acquisition and exact run/attempt.

The controller must locate artifacts through the **exact run and attempt's job
records**, match each expected artifact/profile to its producing upload step and
artifact ID, reject duplicates/expired/wrong-attempt artifacts and require exactly
the expected qualification member. Match the finished provider job/check to the
required name and Actions app 15368, repository, workflow path/reviewed immutable
source, event, target, base/head/tested merge and ordered parents. Compare policy
digest/pins with trusted reviewed source and independently derive expected
obligations from that source. Verify actual provider step outcomes and job result,
including that finish/upload executed successfully; do not trust a candidate's
serialized outcomes, green job name, same-app reporter or older successful attempt
alone. Missing, stale, mismatched, malformed or unverifiable evidence forces FULL
or blocks. This repository implements no controller feature or admission service.

A previously unresolved failed product integration remains an independent active
baseline block. NOT_REQUIRED cannot clear it. Preserve original failed attempts
regardless of later successful qualification. #186's authorized retry did not
establish a recorder fix; #176 and #183 retain their historical unresolved limits.

## Qualification and measurements

The implementation candidate changes workflow/classifier/tests and therefore
requires fresh FULL remote qualification. Controller publication and exact run/
attempt retrieval remain pending. No actual hosted docs event or hosted execution
cost is claimed from local tests. Target documentation execution is under 90 s
excluding queues; measure checkout/history, each policy/validation/report phase,
focused tests and artifact overhead, per-job/workflow intervals and summed runner
time separately. Queue delay is separate. Classification runs per job to bind its
own checkout; focused stdlib tests run once in Architecture's x86_64 OFF job.

Local evidence and wall/user/system measurements are in the private controller
handoff. Retained inactive-path timings are historical/scoped, not active hosted
throughput. General product-change postmerge qualification stays FULL; no old
product PASS is transferred to a new SHA. Original feedback comparisons remain
record-only/UNKNOWN where hosted configured closure is missing. Whole-PR review,
all applicable exact-candidate checks and normal protected integration remain.
This slice does not close #110, #176, #183 or broader #108/#111 work or protected holds.

# Narrow documentation CI policy — inactive proposal

Refs [#110](https://github.com/martinkoenig/mantis-studio/issues/110) and
[PR #185](https://github.com/martinkoenig/mantis-studio/pull/185).
Owner approval of activation and protection changes is outstanding. This contract
specifies an executable observation and an inactive qualification proposal; it is
not an accepted replacement gate. **Effective qualification remains FULL** for
both proposed outcomes. Classifier success is never product-test success.
There is no activation flag or code path that skips product work.

## Executable local contract

```sh
python3 -B tests/ci/docs_ci_test.py
python3 -B tools/ci_docs.py --repository . --event pull_request \
  --ref refs/pull/185/merge --base BASE_SHA --head PR_HEAD_SHA --merge TESTED_MERGE_SHA --validate
python3 -B tools/ci_docs.py --repository . --event push \
  --ref refs/heads/develop --base EVENT_BEFORE_SHA --head EVENT_AFTER_SHA --validate
```

`mantis-docs-policy-v1` / `informational-reports-v1` is separate from the static
and configured shadow contracts. No dependency graph is loaded or traversed.
Every JSON result records proposed DOCS_ONLY or FULL, effective FULL,
`execution_authorized=false`, `closure_complete=false` and
`product_tests_executed=false`. The optional validator has its own status and
scope. A failed validation cannot qualify documentation even if the proposal
field says DOCS_ONLY. CLI acquisition/validation failure exits nonzero; an
ordinary conservative FULL decision is a successful observation, not a test PASS.

The collector acquires the complete raw NUL-delimited diff with status, both
rename paths, modes and object IDs. It binds event/ref, immutable commits, trees,
ordered parents and actual tested checkout. PR compares base to the actual merge
with parents exactly `[base, PR head]`; base need not be ancestor of PR head.
Push compares the complete before/after range and requires forward ancestry.
All-zero/missing objects, shallow/missing history, changed refs/checkouts,
nonforward pushes, unsupported events and main/release pushes select FULL.
Local refs do not authenticate provider event data. The adapter takes bounded
provider values from environment as data; it never interpolates them into shell
source. There are no path-filtered Git queries or worker-declared change lists.

Existing `LocalGit` acquisition owns bounded children and preserves replacement,
configuration, hook, external diff/textconv, lazy-fetch and transport protections.
Limits include five seconds per Git command, 1 MiB diff/history output, 4096
records, 64 KiB commit headers and bounded cleanup. Every entry is examined;
empty deltas are FULL. Only existing ordinary `100644` blob modifications at the
following exact paths are eligible. Add/delete/rename/copy/type/mode changes,
symlinks, gitlinks, executable Markdown, ambiguous/unsupported names and unknown
Markdown are FULL. Both ends of moves remain in the acquisition evidence.

## Reviewed allowlist and consumer audit

Audit endpoints: transferred PR `d7d08f6c1f8ddfcc57fc7a04b8e07bf8c28753b1`
and develop `66fa757ca8978a20e87b39d1c8da3ba55fa7b684`, followed by the
combined candidate. Inspect tracked build/test/tool/package/workflow consumers,
including CMake install/configure/generation/globs, Python source manifests and
qualification input inventories. Search exact basenames and directory/glob
adoption, rather than relying on the Markdown suffix. The admitted reports are
outside those input sets; references in prose are navigation, not execution.

| Exact path under `docs/engineering/` | Informational scope |
| --- | --- |
| `apt-dependency-phase-evidence.md` | Retained post-split APT observations and their measurement limits; no dependency-install policy. |
| `studio-bridge-build-baseline.md` | Historical configured compilation measurements; no build instructions consumed by a tool. |
| `studio-app-bridge-pair.md` | Historical app/QML bridge comparison, evidence and exclusions; no generated/build/package input. |
| `project-capabilities-startup.md` | Bounded historical startup investigation and unresolved #176 finding; absent at the PR endpoint, existing at develop and the merged candidate. Its original addition is FULL. |

No direct or directory-wide machine/package/gate adoption was found in the
inspected tracked consumers at either endpoint. This is a reviewed narrow policy,
not proof of arbitrary future dependency closure. Adoption of an admitted report
as a machine, package or normative gate input invalidates this review. Changing
such a consumer already makes the candidate FULL; reassess before subsequent
report-only candidates.

Explicit exclusions include AGENTS, BUILDING, CONTRIBUTING, ROADMAP, architecture,
ADRs, security, licensing, worker/policy instructions, this contract, the
allowlist/classifier/validator/proposal and every workflow/build/test/toolchain
input. `sdk/python/README.md` is `pyproject.toml`'s readme and an embedded
`_build_backend.py SOURCE_FILES` / `MANIFEST.in` input.
`docs/client-sdk/README.md` is captured by
`tests/qualification/python-control/run.py`. Both are FULL.
The legacy shadow policy's broader policy classifications remain unchanged.

## Lightweight validation scope

Validation uses committed candidate blobs and exact `ls-tree` entries, never dirty
worktree content. It runs only for a completely eligible delta; FULL candidates
report `not-applicable`, not a documentation pass. It checks UTF-8, no control
characters other than LF/tab, no CR, final newline, trailing spaces/tabs, conflict
markers and balanced backtick/tilde fences. It never executes code blocks.

The supported link subset is single-line inline `[label](destination)` (including
images), without nested/escaped labels, whitespace, titles or nested destination
parentheses. Inline code spans and fenced code are excluded from link checking.
HTTP(S)/mailto destinations are counted but never fetched or validated. Supported
local destinations are ASCII relative file paths using letters, digits, `_./-`;
resolve `..` within the committed tree and require a `100644` blob. Directories,
symlinks/gitlinks (including path ancestors), outside-tree targets, anchors,
queries, percent encoding, reference links and HTML a/img links are unsupported
and fail when encountered. Bare text/URLs and shortcut bracket text are outside
this link subset. This is not a complete Markdown parser, anchor checker or
external-link audit. Unsupported inline syntax fails explicitly.

Limits: 256 KiB per report, 1 MiB aggregate document bytes, 256 links. Read-only
Git commands retain their inherited output/time bounds. No content-derived shell
command, filesystem open, network request or symlink traversal occurs.

## Inactive workflow template and trust boundary

No `.github/workflows/documentation.yml` is installed in this delivery. Full
history transfer and hosted setup have not been measured against the intended
**90 s job target excluding queue delay**. The following exact additive template
is available for separate review/measurement; it changes no existing job or
required context. Adapter tests execute PR/push, absent-base, stale identity and
shell-metacharacter inputs offline. Workflow wiring assertions cover these keys.

```yaml
name: documentation-policy
on:
  pull_request:
  push:
    branches: [develop]
permissions:
  contents: read
jobs:
  documentation:
    name: Documentation policy and validation (FULL retained)
    runs-on: ubuntu-24.04
    timeout-minutes: 2
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
          fetch-depth: 0
      - name: Observe committed candidate and validate eligible reports
        env:
          DOCS_BASE: ${{ github.event.pull_request.base.sha || github.event.before }}
          DOCS_HEAD: ${{ github.event.pull_request.head.sha || github.event.after }}
        run: |
          python3 -B tests/ci/docs_ci_test.py
          status=0
          python3 -B tools/ci_docs.py --github-env --validate > documentation-policy.json || status=$?
          python3 - <<'PY'
          import json, os
          from pathlib import Path
          r = json.loads(Path('documentation-policy.json').read_text())
          with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as f:
              f.write('Proposed: ' + r['proposed_qualification'] + '\n\n')
              f.write('Effective: FULL. No product execution authorized or proved.\n')
              f.write('Validation: ' + r['validation']['status'] + '\n')
              f.write('Reasons: ' + ', '.join(r['reasons'] + r['validation']['errors']) + '\n')
          PY
          exit "$status"
```

PR/fork code and artifacts remain untrusted, including this candidate's policy
implementation. The template uses read-only permissions, no persisted checkout
credentials, secrets, writes, trusted cache publication or privileged artifact
execution. No workflow-level filters can strand contexts. Checkout may fetch
history; the classifier is offline/read-only. Incomplete acquisition visibly
selects FULL and fails observation. A full-history checkout is a prerequisite,
not an unmeasured promise of lightweight hosted timing. Measure checkout, hosted
setup, tests, policy/validation and combined job before installing this template.
It adds observation cost and saves **zero current required pipeline time**.

## Exact proposed protection transition — OWNER APPROVAL REQUIRED

The source-defined check inventory in [the broader proposal](selective-ci-proposal.md#exact-ci-inventory-before-considering-any-replacement)
remains applicable: five Architecture, two Python-control, six Python-artifact,
two standalone SDK, plus two configured-toolchain jobs on PR/manual only.
Ordinary source sets are 17 PR / 15 develop-push jobs, with path-scoped
agent-efficiency `analyzer` additional when applicable; counts are observations,
not permanent admission rules.

Current retained required bindings (GitHub Actions app/integration **15368**):
`linux (ubuntu-24.04, ON)`, `linux (ubuntu-24.04, OFF)`,
`linux (ubuntu-24.04-arm, ON)`, `linux (ubuntu-24.04-arm, OFF)`, `sanitizers`.
**Controller must refresh effective rules through its normal evidence path
before finalizing a replacement.** This retained snapshot is not freshly fetched
rules evidence. Every applicable full workflow must still execute now.

Proposed exact transition, conditional on that refresh and explicit owner approval:

1. Observation stage: retain those five bindings unchanged. Proposed optional
   context `Documentation policy and validation (FULL retained)` uses Actions
   15368 on every PR/develop push; never substitutes for a product context.
2. Qualification rehearsal: introduce `CI integrity` (Actions 15368), on every PR
   and develop push without filters, **alongside** those five requirements while
   FULL still runs. It must actually verify trusted workflow revision, provider
   identities/attempts and all event-applicable executions or approved omissions.
   No such admission enforcement is implemented here.
3. Only after qualified enforcement and an explicit owner decision: proposed
   required set becomes solely `CI integrity` / 15368 in place of the five named
   bindings, subject to any additional requirements found by the refresh. FULL
   decisions still require every applicable product execution; eligible approved
   documentation decisions require actual lightweight success plus independently
   verified baseline/equivalence/source-receipt obligations below. Record each
   omitted product obligation as **not executed, evidence scoped to baseline**.
   Do not emit success under any omitted product job's old name.

A same-app matching name does not pin trusted reporter code. GitHub's skipped or
neutral aggregate and a green wrapper around skipped work are insufficient.
The broader proposal's same-app spoofing and skipped-aggregate rejection,
independent enforcement, fork/stale-base/cancellation/missing-context rehearsal
remain prerequisites. There is no admission service in this delivery. Until those
controls exist, keep all existing requirements and unconditional FULL. Missing,
failed, cancelled, stale, unsupported or ambiguous evidence means FULL/HOLD,
never borrowed PASS. Preserve full contexts until protections no longer require
them; do not create pending contexts through filters.

Rollback order: hold selective admission; restore unconditional full execution;
keep all required reporters truthful; requalify affected exact candidates and
resulting SHAs; verify original five actual executions and app bindings; owner
restores/verifies original requirements; only then retire replacement reporting.
Do not retry automatically, hide failures or interpret rollback as past coverage.

## Candidate versus postmerge input equivalence

No fresh provider-tested PR merge or resulting develop identity exists for this
local delivery yet; their exact equivalence is UNKNOWN/FULL. The current mixed
feedback/policy candidate itself requires FULL.

Commit equality and equal command counts cannot establish input equivalence.
Compare complete tracked bytes/modes and the actual identified consumer closure
between PR-tested merge and resulting develop, with source-specific receipts:

| Input | Required comparison / consequence |
| --- | --- |
| Sources, headers, CMake/options and generated version metadata | Full tree delta plus consumers, configure inputs/options and generated values. CMake versions are literals, but repository-wide commit independence is unproved. |
| Qt/native/sanitizer profiles, Protobuf/QML/AUTOMOC/RCC outputs | Same per-profile source/toolchain/generator/options and generated bytes; one profile cannot cover another. |
| Packages/install trees, Python manifests and embedded README/LICENSE | Compare actual embedded inputs and generated provenance; changed package/provenance bytes require fresh receipts, not an artifact-identity claim. |
| Toolchain/dependency identity, runner image/environment/cache state | Compare authenticated resolved identities and cache role. Unknown or event-dependent behavior is UNKNOWN/FULL. |
| Event-specific behavior | Push-only trusted cache saves differ from PR; configured-toolchain runs on PR/manual, not push. Neither transfers by assumption. |
| Qualification/source provenance | ALG04 campaign and ALG03 public-PLY qualification inspect HEAD/tree, clean status and GITHUB_SHA. Receipts are source-specific even when product bytes match. Fresh resulting-SHA receipts remain necessary. |

Concrete shorter-postmerge proposal for an eligible report modification atop an
already qualified baseline:

- Freeze the hypothetical plan before results. Bind baseline full run/attempts,
  all applicable profiles and actual executions to its exact source/trees,
  dependencies and independently reviewed evidence. A red/unknown baseline is
  ineligible; classification never repairs baseline health.
- Compare actual event before/after, PR base/head/tested merge and resulting
  develop; acquire complete raw deltas and tracked bytes/modes. Reconfirm the
  informational consumer audit and all closure inputs above. A moved base,
  extra/mixed delta, workflow/policy/input adoption, identity drift or unproved
  generated/package/toolchain/event equivalence is UNKNOWN/FULL.
- On the **resulting SHA**, execute the documentation CLI with validation and
  policy regressions, verify the committed lightweight workflow/policy definition
  against the trusted reviewed revision, and produce fresh source/tree/clean/event
  and package/qualification provenance receipts wherever consumers bind identity.
  This proposed receipt work is not implemented by the classifier. If an existing
  receipt needs product execution or cannot be refreshed without it, run FULL.
- Keep prior product outcomes labelled qualified **only for the baseline inputs**.
  A new docs receipt is documentation success for the resulting SHA; it is neither
  fresh product PASS nor proof of byte-identical artifacts. General product-change
  postmerge reduction remains unqualified and inactive. Retain full audits/cuts
  from the broader proposal unless the owner explicitly approves exact changes.

This first delivery cannot prove all event/runner/generated/provenance equivalence,
so postmerge reduction stays a concrete proposal, with UNKNOWN/FULL fallback.
The #186 attempt-1 x86_64 OFF recorder failure remains historical evidence despite
the owner-authorized successful retry. #176 remains unresolved; #183's failed
sanitizer integration/retry is not retroactively qualified by newer develop checks.
No common cause with the #185 ARM fixture rejection is established.

## Local verification and measurement

See the controller handoff for exact source identities, commands, measured
wall/user/system costs, negative sensitivity/restoration and evidence references.
Local measurements exclude checkout, history transfer, hosted setup and queue
time. Runner execution minutes and end-to-end hosted time remain UNKNOWN.
Independent review covers the original feedback implementation and real-data
comparison as well as this policy, tests and proposal. Fresh full candidate and
resulting-develop checks remain required; this slice does not complete all #110,
#108's two-slot decision, #111 consolidation or any protected hold.

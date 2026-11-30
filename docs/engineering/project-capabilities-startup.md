# Project capability startup investigation

Refs [#176](https://github.com/martinkoenig/mantis-studio/issues/176).
Source: `12a81811a62957f59a6fd3e467ffac24fb7a22ec`, 2026-11-30.
Five matched pairs established modest local residency and overlap effects,
without reproducing the historical startup failure. **No fixture correction is
justified; #176 remains unresolved.**

The original successful full build was reused after checking source/configuration
and binary hashes: Linux x86_64, GNU 13.3.0, CMake 3.28.3, Ninja 1.11.1,
Python 3.12.3, headless Debug, testing and sanitizers enabled, empty native
compiler launchers. Compile/link rules retain ASan/UBSan; compilation retains frame pointers;
the daemon declares dynamic ASan/UBSan dependencies. Runtime package versions
are 14.2.0. All runs retained `ASAN_OPTIONS=detect_leaks=1` and
`UBSAN_OPTIONS=halt_on_error=1`, without LSan/preload/library-path/symbolizer
overrides. No rebuild or new detector-effectiveness qualification occurred.

The initial restricted-context CTests both failed before product launch in
0.07 s. One targeted trace identified socket construction `EPERM`, with zero
spawn attempts. Those failures and receipts remain preserved. A first resumption
passed the disposable loopback lifecycle but stopped on additional route/proxy
audits; the operator subsequently withdrew those extra requirements. The latest
mandatory first-command loopback lifecycle passed again, exit 0.

The ensuing sandbox CTests reached expected Locked snapshots in 128 ms each,
then failed: public at the capability client (6.36 s), negative-writer at shutdown
(2.20 s). One unchanged public-fixture diagnostic retained child output and found
LeakSanitizer's fatal tracing error and its “does not work under ptrace” hint in
both daemon and client. All three children were reaped. This is an execution
context failure, not evidence of the historical startup cause. Native Auto-review
then allowed the same guarded strict-sanitizer command. Both original CTests
passed, public **6.40 s**, negative-writer **2.26 s**, total 8.67 s, exit 0:

```bash
mantis-heavy-build env ASAN_OPTIONS=detect_leaks=1 UBSAN_OPTIONS=halt_on_error=1 \
  TMPDIR="$PWD/build/issue176-private/resume-2/tmp" /usr/bin/time -v \
  ctest --test-dir build/sanitizers -j1 --output-on-failure --no-tests=error \
  -R '^project-public-capabilities(-negative-writer)?$'
```

Native execution was likewise approved for the bounded comparisons below.
The original driver remains unchanged; an amended private version records
probe cost and cleanup failures separately. All arms execute the real gated
public fixture, including real busy refusal and completed replay.

The first hypothesis varied only declared executable residency: independent
regular-file copies of identical daemon bytes, verified before treatment and
after execution; file-local eviction of those copies, then a sequential read
for one arm. No shared-file eviction occurred. Explicit original plugin-host
and recipes paths account for copied-executable defaults. Launch order,
authentication, empty private peer plugins and readiness bounds are unchanged.
`mincore` immediately before launch measured **0/50,126** resident ELF load
pages in every low arm and **50,126/50,126** in every read arm. Order was
low/read, read/low, low/read.

| Pair | Low: first valid snapshot / refusals | Read: first valid snapshot / refusals |
| --- | --- | --- |
| 1 | 159.79 ms / 5 | 128.98 ms / 4 |
| 2 | 161.66 ms / 5 | 130.19 ms / 4 |
| 3 | 157.06 ms / 5 | 126.47 ms / 4 |

These intervals start at the Locked `Popen` call and end at the first snapshot
with the exact expected project identity. Existing Startup terminal intervals
were 137–172 ms, including a separately recorded 9.57–11.31 ms prelaunch
residency probe. Preparation cost 344–433 ms per arm precedes fixture execution;
it is not a proposed default prewarming optimization. The approximately 31 ms
difference is close to one existing 30 ms retry interval. Terminal process-wide
major faults were six versus zero, with 200 MiB versus zero reported read bytes;
these counters do not attribute individual faults to executable pages. CPU was
90 ms versus 60–70 ms. TCP-table samples were unavailable in the third pair;
real snapshots, expected executable identity, held lock and busy refusal still
provided independent functional evidence. Unavailability was not called absence.

The second hypothesis tested startup competition with one fixed, fully resident
private executable inode. Two pairs reverse overlap/serial order. The serial
diagnostic waits for the primary's authenticated expected-project snapshot
after registering ownership/retirement, then launches Locked. Its wait remains
inside the combined interval; no product launch-order change was made.

| Pair | Overlap: Locked / combined | Serial: Locked / combined |
| --- | --- | --- |
| 1 | 128.36 / 139.40 ms | 98.84 / 232.17 ms |
| 2 | 131.00 / 141.85 ms | 99.39 / 232.63 ms |

Combined means primary spawn through Locked's first valid snapshot. Serial
primary waits were 122.40/122.43 ms. Both modes used 70 ms Locked CPU, zero
observed major faults and zero reported read bytes. Serialization shortened
Locked's interval by about one retry but increased combined startup by about
90 ms. It supplies no justification for a launch-order correction.

The evidence ranks residency and competition as demonstrated **small local
effects**, not sufficient local reproductions of a multi-second failure.
Loader/ASan initialization remains inseparable from other early work. The third
considered cause, Store/filesystem/lock initialization, showed progress: around
100–107 ms, read arms already held the lock with published manifest and SQLite
present, while low arms still lacked the project directory; all reached runtime
readiness. Some read-arm samples showed I/O wait. A missing directory cannot
identify pre-main blocking, and these observations establish no Store defect.
No additional pair was spent without a discriminating failure.

All ten experimental arms passed; all 30 owned children were reaped. Each
terminal sample retained a live expected executable, expected project and held
lock. Original registrations still have `TIMEOUT 45`, 100 peer attempts and
the original backoff. Native CTest receipts verified replay gate entry/release,
busy refusal, writer saturation, recoverable recording and replay refusal.
Ordinary successful shutdown was exercised; no new stalled startup or assertion
unwind qualification or Debug regression was claimed without a correction.

Residency comparisons cost 41.16 s wall, 3.63 s user and 2.37 s system CPU;
overlap comparisons cost 25.93 s wall, 1.80 s user and 0.97 s system CPU.
Maximum reported RSS was about 247 MiB per campaign, not aggregate memory.
Six private executable copies occupy about 1.59 GiB. The reused original build
cost 394.92 s and approximately 13 GiB output; it was not repeated. Raw logs,
per-arm receipts, source/binary hashes and one-use reproduction drivers remain
private for independent review. Diagnosis stopped within the 90-minute budget.

The [trusted hosted summary](https://github.com/martinkoenig/mantis-studio/issues/176#issuecomment-7258042141)
still records 2.661 s and 81 refusals; the
[#184 push and retry](https://github.com/martinkoenig/mantis-studio/actions/runs/46254862115)
remain failed historical results at `6b8a87d62705e9e7b76b799365f2aeb733ef1d1c`.
#183's disposition is unchanged. The next useful observation is CPU, fault and
read-byte progress at the existing one/two-second checkpoints on a genuinely delayed
expected child, correlated with project and listener phases. Local success does
not establish historical cause, hosted ARM64 behavior, general sanitizer
cleanliness or CI savings. No fix PR is proposed; independent review and required
exact-candidate CI remain mandatory for any later correction.

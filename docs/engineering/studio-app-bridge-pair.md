# Shared Studio bridge compilation for the app and calibration QML test

[Issue #183](https://github.com/martinkoenig/mantis-studio/issues/183) gives `bridge.cpp` and the `bridge.hpp` / `preview.hpp` moc output one private object owner, `mantis-studio-app-bridge`. Only `mantis-studio` and `mantis-studio-calibration-qml` consume its objects. They keep their distinct link lists, driver AUTOMOC and [existing shared RCC owner](studio-qml-resource-pair.md). The [group C test owner](studio-bridge-group-c.md) is unchanged.

## Matched build observation

Baseline: `b1809d327e4888d7308c63b884706ca67810090f` (tree `64bf1ec3a5466c0a3d9dbf16817de5a0ad179390`). Measured candidate before this report: `8849d311f3cfcb8dfe2101a568e81d82df5e22a8` (tree `dd0e748ef01b4e33153a1561f78374a24d614518`). Both snapshots matched Git bytes and modes and used matching input mtimes. Only `CMakeLists.txt` differed.

Native Ubuntu 24.04.5 x86_64, GCC 13.3.0, CMake/CTest 3.28.3, Ninja 1.11.1, Qt/moc/RCC 6.4.2, `protoc` 3.21.12 and Python 3.14.9. Ninja Debug; Studio and testing ON, sanitizers OFF, empty C/C++ compiler launchers. Baseline ran first under one `mantis-heavy-build` lease with two Ninja jobs. Each cold run started with empty build outputs after configure; OS caches were not flushed. Configure and serial tests are outside the build times.

```sh
ninja -j2 -d explain -v mantis-studio mantis-studio-calibration-qml
ctest -j1 --output-on-failure --no-tests=error -R '^studio-(ui-m0-cli|calibration-qml)$'
```

| Phase | Completed commands, baseline → candidate | Baseline wall (s) | Candidate wall (s) |
| --- | ---: | ---: | ---: |
| Cold | 55 → 56 | 114.594 | 125.706 |
| Unchanged | 0 → 0 | 0.032 | 0.064 |
| `bridge.cpp` mtime only | 6 → 4 | 13.605 | 13.000 |
| Original source mtime restored | 0 → 0 | 0.032 | 0.032 |

| Completed work | Cold baseline → candidate | Mtime-only baseline → candidate |
| --- | ---: | ---: |
| Bridge C++ compile | 2 → 1 | 2 → 1 |
| Substantive bridge/preview header moc compile | 2 → 1 | 0 → 0 |
| Pair AUTOGEN actions | 2 → 3 | 2 → 1 |
| Empty driver wrapper compile | 0 → 2 | 0 → 0 |
| Executable links | 2 → 2 | 2 → 2 |
| Other prerequisites, including drivers and RCC | 47 → 47 | 0 → 0 |

Verbose completions reconciled with phase-local `.ninja_log` producers, counting multi-output rules once. The timestamp control changed only the bridge source mtime and restored its bytes, mode and mtime; neither no-op changed the Ninja logs. The duplicate-producer control configured an extra real calibration `bridge.cpp` owner in a disposable copy. The ownership check rejected it (exit 3). Exact CMake bytes and generated compile/test/install inputs were restored; the matched fresh graph also matched (AUTOGEN phony prerequisites compared as sets). No timed build was repeated.

## Inputs, startup and behavior

- **Compile and generation.** The real compile commands, effective macro maps, preprocessed translation units and ordered compiler dependency paths matched after normalizing source/build and AUTOGEN owner paths. The first `-fPIE` becomes `-fPIC`, but the later Qt `-fPIC` still yields `__PIC__=2` and no `__PIE__`. Both generated header moc bodies matched after path normalization. `mantis.pb.h` and `.cc` matched byte-for-byte; the order-only generation path and the recorded header dependencies remained. Both drivers keep their AUTOGEN scans, with no driver-specific moc body; the candidate wrappers contain no code or initializer.
- **Link and startup.** Each executable retained its ordered non-object link arguments and `DT_NEEDED` entries. Actual `.init_array` entries were resolved to symbols and source in all six ELFs. The only order change was bridge startup moving before the driver; header moc still precedes both, and RCC still follows both. The header moc constructs the same 11 guarded schema/spatial values before either moved slot, and both slots refer to those same guards. Relocations resolve to the same operands (including the calibration driver's literals at shifted offsets). Its local warning list and teardown do not depend on bridge startup. Each ELF has one `StudioBridge` and one `MeasurementView` meta-object provider, and one RCC registration path. Linked resource arrays and the 78 aliases and payloads match.
- **Existing tests.** Both CTests passed on both linked pairs after the cold build and again after timestamp restoration (2/2 in each run). Their assertions, commands, offscreen/software settings and 45 s / 30 s timeouts were unchanged. The tests exercise the original CLI and screenshot paths and the seven-stage calibration workspace, including stale and fresh activation confirmations.
- **Standalone and other builds.** Both testing-OFF standalone apps built without Qt Test and passed the original CLI script directly using its configured environment and 45 s bound. Standalone keeps one bridge and one header moc compile and adds one AUTOGEN action and one empty wrapper compile (50 → 52 commands). The unrelated configured compile/graph inputs and normalized CTest registrations matched in all three configurations (224 Studio/testing ON, zero testing OFF, 181 Studio OFF/testing ON). The Studio OFF graph did not resolve Qt. Generated install metadata matched; develop has no Studio install rule. Standalone Plugin SDK install inputs and the eight files actually installed into private prefixes matched. The SDK qualifier records the changed root CMake file as a provenance input; that file does not produce the standalone package.

The demonstrated reduction is in duplicate compile work for this pair, not a general elapsed-time speedup. There is no standalone, full-build, CI, ARM64, packaging, hardware or wider runtime qualification claim. Raw evidence is retained privately under #99; exact-head hosted checks and independent review remain required. [#111](https://github.com/martinkoenig/mantis-studio/issues/111) remains open for broader equivalence, controlled APT/native comparisons and authenticated provenance.

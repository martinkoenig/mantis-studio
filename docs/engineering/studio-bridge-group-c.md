# Shared Studio bridge compilation for group C tests

[Issue #181](https://github.com/martinkoenig/mantis-studio/issues/181) extends the [#171 test pair](studio-bridge-test-pair.md) to Scan, Devices and Projects. All five executables now use the same test-private `mantis-studio-test-bridge` object target. **Actual bridge compilations fell from four to one** in both the cold and bridge-only timestamp builds. All 33 affected CTests passed on both builds.

## Paired measurement

Measured 2026-11-28 UTC. Baseline: `794d670bd1c93e40bcc4958037986a317bda7441` (tree `d63a77c45a3b260ea6cc2a25c61f313797a32736`). Candidate before this report: `a3feb6014d148bf8f9a251ab80fb8fd4d4e728ba` (tree `6f92dd32e95bf5ae5d32a9c8c1c2a8f62b339b2b`, `CMakeLists.txt` blob `df44e368f4790f0d923db4cea27e590f2cf6d6ca`). Both fresh source snapshots matched their Git blobs and modes; source mtimes matched across snapshots so that RCC did not embed different input timestamps.

Native Ubuntu 24.04.5 x86_64, GNU C++ 13.3.0, CMake 3.28.3, Ninja 1.11.1, Qt 6.4.2 and `protoc` 3.21.12. Configure with Ninja Debug, `MANTIS_BUILD_STUDIO=ON`, `BUILD_TESTING=ON`, `MANTIS_SANITIZE=OFF`, exported compile commands, system C/C++ and Python, and empty C/C++ compiler launchers. The two sequences ran baseline first under one `mantis-heavy-build` lease, with no build/test overlap:

```sh
ninja -j 2 -d explain -v mantis-studio-scan-tests mantis-studio-devices-tests \
  mantis-studio-projects-tests mantis-studio-home-tests mantis-studio-ui-m0-tests mantis-python
ctest -j 1 --output-on-failure --no-tests=error \
  -R '^studio-(scan-|devices-|projects-|home-|ui-m0-qml$)'
```

Run Ninja cold (empty build outputs), unchanged, after advancing only `bridge.cpp`'s mtime, and after restoring it. Source bytes, modes and mtimes were restored; generated inputs were unchanged by the touch. Run CTest on each resulting set of ELFs, using the original registrations and the generated Python wire module.

| Build phase | Baseline wall (s) | Candidate wall (s) | Baseline completed edges | Candidate completed edges |
| --- | ---: | ---: | ---: | ---: |
| Cold | 167.691 | 138.638 | 80 | 77 |
| Unchanged | 0.032 | 0.065 | 0 | 0 |
| `bridge.cpp` timestamp only | 27.551 | 14.457 | 13 | 7 |
| Restored | 0.065 | 0.065 | 0 | 0 |

Completed commands were reconciled against Ninja progress and the phase's `.ninja_log` rows, counting multi-output commands once. Both no-op phases left the timing and dependency logs unchanged.

| Completed work | Cold base → candidate | Timestamp base → candidate |
| --- | ---: | ---: |
| Bridge compile | 4 → 1 | 4 → 1 |
| Substantive bridge/preview header moc compile | 4 → 1 | 0 → 0 |
| AUTOGEN actions (including driver-only scans) | 6 → 6 | 4 → 1 |
| Empty driver moc wrapper compile | 2 → 5 | 0 → 0 |
| Executable links | 5 → 5 | 5 → 5 |
| Other prerequisites, including drivers and resources | 59 → 59 | 0 → 0 |

The build removes three bridge compiles and three substantive moc compiles cold, adding three empty wrapper compiles. Incrementally, all five executables still relink and no moc object recompiles. These are fixed-order observations with unflushed OS caches, not a general speedup or a prediction for full builds, CI or ARM64.

## Configured and linked equivalence

- **Compiler and wire inputs.** Actual Ninja compile commands reconciled with the compilation database. The three former bridge/header-moc owners differ from the shared object only in AUTOGEN and output bookkeeping and their first PIC flag (`-fPIE` versus `-fPIC`, followed by the same Qt `-fPIC`). Actual `-E` and macro output matched after normalizing snapshot and owner paths; effective PIC macros, ordered include and define flags, and 642 bridge / 633 header-moc compiler dependency paths matched. Ninja retained the order-only path to the C++ generator, and `mantis.pb.h` appeared in the actual bridge depfiles. Generated C++ and Python wire files and both generated header moc bodies matched byte-for-byte.
- **Link and startup.** Each ELF has one `StudioBridge` and one `MeasurementView` meta-object provider, its original driver meta-objects (none for Devices) and one original RCC initializer. Scan, Projects, Home and UI M0 retain their byte-identical driver `.moc` files. The five resources remain separately generated and linked; their generated inputs and output matched after path normalization. The 26 ordered library fragments, non-object link arguments and `DT_NEEDED` order were unchanged. Source-attributed ELF initializers show only the bridge/driver swap in Scan, Devices and Projects; Home and UI M0 kept their order. Header moc initializes the same guarded schema/spatial constants before either swapped slot. The driver-only fixture lists and teardown are local, neither moved initializer calls into the other, and RCC still initializes after both.
- **Behavior and boundaries.** All **33/33** selected registrations passed serially on each tree, including Scan capture-wire and the Scan, Devices, Projects and Home wire checks. All 224 normalized Studio ON CTest registrations matched, including commands and properties. Sixteen unaffected Studio command closures matched, including the shipping app; the app and its CLI test were not run locally. Studio OFF/testing ON and Studio ON/testing OFF retained their configured graphs and registrations, with the group C test targets absent in both and no Qt package resolution in Studio OFF.
- **Duplicate-owner control.** Adding `bridge.cpp` to Scan again in a disposable candidate copy configured successfully; the real compile-ownership check rejected precisely the extra Scan producer (exit 3). Restoring the exact CMake bytes regenerated the same normalized commands, Ninja graph and CTest metadata and passed the check. Private raw receipts are retained for review under #99. No measured build or test phase failed or was repeated.

This is a test-only result, not application runtime qualification, ARM64 timing, or evidence for wider resource sharing, APT/cache changes, or authenticated dependency provenance. Full exact-head CI and independent review are required; #111 remains open.

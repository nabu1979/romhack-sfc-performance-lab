# Evidence authority and historical candidates

Read `results/release-summary.json` first. It distinguishes strict comparisons, exact-stream frame-cutpoint qualification and the two bounded native-exit timing qualifications. A raw `release_gate_pass: false` in a per-case report is retained even when a separate, named qualification closes that specific issue.

## ROM families

- Original JP rev0: `61f42097ef04b8c0605fad8f994e8ed14a7a6408abf33a02b9a71b5049efca21`.
- Delivered v0.2,98 bytes: `21f82f897bfbd977ee51ccc5b1d657dd892c41c181a1849b1882aa49bc469617`; control `68d93d157ad73846f67fb7a13f3b5c5aaacaa0b0d46a684c8fabda52d89a5f3a`. Prefix `v02-` is authoritative. `off-v02-` checks observer noninterference; `diagnostic-v02-` provides qualified timing evidence.
- Earlier102-byte candidate, **not delivered**: `282c6496b75ff9502d3271a98211e3bfb2a60df3200997839b4f73af2b6cf4a0`; control `aaacdcd3ea82d2e449dcc67643ed1972156ee4a7da51ed888bd834aa90f687cf`. Prefix `final-` is historical despite the name. It used a broad common-initializer restore, rejected for unnecessary normal-entry timing effects. Rebuild with `build_common_restore_candidate.py`.
- Earlier Stage4-only candidate: `e2c71063c849d8dfffb7ba653eefdf5466a49f3d2671b0e86a2f2ea410b2bf06`; control `991bd0524270e8c98f0022fed0bd1d2d5dbc1ec8ec837ceea6094bafaa86b0e0`. Prefix `revised-`. Rebuild with `build_stage4_candidate.py`.
- v0.1: `d39cd7fa8a5f89f2f65a7b6adf7fcbede07549de2cf6399e0852cf80a1a531e0`; control `bf3e41e69434e0dfaf8df636da6aeb3289a7241d4ec75f5dd6060e2cd3261b35`. Most unprefixed entry/boss/fixture records use it. Its flight and Sarl visual regressions are historical failures, not current passes.

The input/provenance graph includes exploratory attempts because some are real ancestors of later successful routes. A filename containing “finisher” does not prove a hit or clear. The main report names successful native transitions and explicitly distinguishes forced-negative-HP fixtures. `jaba-full-fight` is a bounded attack window, not a full-health clear. `fixture-final-brain-finisher` prepares HP but misses; the later aligned down-shot actually defeats the extra boss.

## Reuse boundaries

`v02-carried-protected-scope.json` carries eight older source/control/fast comparisons only after new v0.2 fast reruns reproduce complete serialized state, AV, job and WRAM files byte-for-byte, with no executed changed restore entry. Other historical samples document baseline coverage and diagnosis. They do not make every old full-frame comparison a fresh final-hash run. Final changed scopes, cold/2P/Mode7 representatives, death/continue, Stage4→5 transition and terminal/title are directly re-compared in v0.2.

`independent-reconstruction.json` records separate power-on reconstructions of seven Stage4 ancestors (4,080 frames) and28 HARD-ending ancestors (28,350 frames). These are original-ROM assisted route reconstructions; they are not unassisted or uninterrupted patched-ROM full clears.

Some early provenance fields were reconstructed from retained launch/input/state artifacts. Their explicit `metadata_kind` and `reconstruction_note` remain unchanged. Missing launch options are not invented. Published provenance removes redundant inline controller rows and deduplicates build records; exact text is recoverable from SHA-256-checked `inputs/index.json`.

## Instrument corrections

The final frontend scopes high-ROM reads by actual address (interrupt dummy reads can have stale PC labels) and filters real PPU/APU banks, including APU port mirrors. The parser applies physical-bank filtering to old logs too. Historical raw scope failures are retained. Empty placeholder event/state counters do not establish coverage. Complete machine-state observer-off checks and guarded input replay provide separate evidence.

One long comparison exceeded the90-second wall limit under concurrent load. It was stopped, retained as failed local execution evidence and manually rerun after load decreased; no incomplete run is accepted. Published successful provenance and finite release gates require all requested frames.

No commercial ROM, firmware, save state, RAM, screenshot, PCM, raw trace or emulator binary is in this tree. Only original code, small IPS patch data, controller/fixture integers, hashes and numeric findings are published to the owner's private repository.

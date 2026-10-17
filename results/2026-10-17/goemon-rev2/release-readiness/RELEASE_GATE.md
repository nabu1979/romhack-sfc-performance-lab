# Goemon Japanese Rev 2 FastROM: v1.0 acceptance gate

Goal: preserve the original game and provide ordinary playable quality with a bounded slowdown improvement. Removing every slow frame is not required. A version number is not itself evidence of completion.

Current measured status: [GATE_STATUS.md](GATE_STATUS.md).

## Required checks

1. Artifact integrity: exact supplied Rev 2 source; reproducible final ROM and independent IPS reconstruction; valid checksum; no unexpected changed bytes; archive CRC and hash checks.
2. Normal operation: cold boot and normal menus, one/two-player movement/jump/attack, pause/resume, death/revival and game-over/restart. No unexplained freezes, corrupted output, missing input or changed content.
3. Coverage of late-game behavior: ordinary controller routes to later stages, distinct town/action scenes, boss entry/combat/defeat and interstage transitions, including final sequence. Clearly separate sampled checks from a continuous full-game run. Saving/loading emulator states is a test convenience, not proof of hardware compatibility.
4. Semantic comparison: exact original/control comparison when timing and input phase are equal; where FastROM avoids a slow frame, compare logical update progression and explain legitimate phase differences. Video-frame-index differences alone are neither proof of corruption nor proof of equivalence.
5. Rendering: measure the location/extent/frequency of known raster differences; inspect representative actual pixels. Do not silently alter original color-math/scroll behavior merely to hide a timing difference. Resolve any issue that obscures actors, geometry or required information. Distinguish objective localization from an unperformed normal-speed visual judgment.
6. Audio: verify commands/sequence and signal diagnostics; actual listening is needed to close the perceptual check. Waveform differences are not automatically audible defects, but command equality cannot establish perceptual identity.
7. Performance: reproduce an actual busy-update scene with the original, a same-layout SlowROM control and the final candidate; verify the observer does not change behavior. Report scene-local update counts, not a whole-game speedup claim.
8. Reproducibility and disclosure: pin the emulator and source changes, record limits and exact input/artifact hashes, store ROM-free scripts and result summaries, explicitly list untested hardware/emulators or whole-game paths. Preserve unrelated projects.

## Release decision rule

Do not label v1.0 while required late-game/boss/transition or listening checks remain unperformed. A bounded candidate can still be shared privately as v0.2 with its known limitations. A confirmed regression requires diagnosis and a re-run of the affected checks after any patch change. Tests of one candidate never silently transfer to changed ROM bytes.

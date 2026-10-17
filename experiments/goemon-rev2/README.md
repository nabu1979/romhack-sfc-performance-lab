## 2026-10-17: Goemon Rev 2 FastROM v1.0

The unchanged v0.2 ROM is now designated v1.0 after completing the planned sampled checks and owner acceptance of the four audio clips and two normal-speed visual comparisons. See the root README's release documentation link and the release-readiness/GATE_STATUS.md record. Full continuous play, stage 7/8 boss clears, hardware and other emulators remain untested. Earlier progress notes below are historical; v1.0 changes packaging and documentation only, not ROM bytes.

# Goemon Japanese Rev 2 FastROM

## Current candidate: v0.2

The private playable v0.2 build adds the existing terrain routine's FastROM mirror to the OAM improvement. See the [v0.2 implementation checkpoint](../../results/2026-10-17/goemon-rev2/V02_CHECKPOINT.md), [current validation evidence](../../results/2026-10-17/goemon-rev2/release-readiness/RELEASE_READINESS.md), and [v1.0 gates](../../results/2026-10-17/goemon-rev2/release-readiness/RELEASE_GATE.md). Recovered sources were clean-built and artifact/IPS reconstruction rechecked. The controlled stage-six 300-frame heavy window improves from 297 to 299 updates; other scenes and full-game performance are not inferred. Ordinary-input coverage now clears the final castle bosses and reaches the ending's 「おわり」 picture. The owner accepted the four presented comparison WAVs, with no whole-game audio guarantee. Normal-speed raster review remains open; v1.0 is not declared. See [gate status](../../results/2026-10-17/goemon-rev2/release-readiness/GATE_STATUS.md) for sampled and untested paths.

Use [release-v0.2/build_patch.py](release-v0.2/build_patch.py) with the exact owner-supplied source to reproduce the current candidate. [release-v0.2/README-ja.txt](release-v0.2/README-ja.txt) documents its delivery scope. ROMs and private states are not stored here.

## Historical initial OAM-only checkpoint

The following records the earlier OAM-only builder, its cost measurements and the outage at that time. Its recovery/heavy-load/pause statements are historical, superseded by the current links above.

# Goemon Japanese Rev 2 OAM FastROM candidate
This is a recoverable research checkpoint, not a completed slowdown-improvement release.

See the [measured findings and missing verification](../../results/2026-10-17/goemon-rev2/CHECKPOINT.md).

The builder requires the exact owner-supplied, headerless Japanese Rev 2 source. It refuses other revisions and refuses to overwrite an output file. ROMs are never included here.

```sh
python3 experiments/goemon-rev2/tools/build_patch.py /private/source.sfc /private/goemon-fast2.sfc
python3 experiments/goemon-rev2/tools/build_patch.py /private/source.sfc /private/goemon-control2.sfc --slow-control
python3 -m unittest discover -s experiments/goemon-rev2/tools -p 'test_*.py'
```

The candidate reduces four sampled OAM routine costs by 9.13–10.84%. This is not demonstrated game-FPS improvement. Rendering-boundary investigation, a real heavy-load comparison, and complete pause/death checks remain open. All emulator/raw evidence needs recovery or rerunning after an execution-workspace failure.

License: GPL-3.0-only. These scripts contain no commercial ROM image.

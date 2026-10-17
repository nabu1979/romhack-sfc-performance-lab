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

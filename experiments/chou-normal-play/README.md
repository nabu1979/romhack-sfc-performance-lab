# Chou Makai-Mura normal-play FastROM

The selected build is FastROM v5 (1 MiB), not SA-1. It starts normally without test-only inputs, scene forcing or gameplay parameter changes.

## Reproduce the selected ROM

Python 3, standard library only:

    python tools/build_chou_fastrom.py /path/to/owner-source.sfc /path/to/new-fastrom.sfc

The source must be the owner-provided headerless Japanese revision-0 image with SHA-256 `514cfb608ef9107739795623973f18ff3aea48eb6c7509e63f957edd10e52378`. Existing output paths are refused. Expected output SHA-256: `be1abb3b6e80610bc871757d24853fcc42df9f94f569a41ff1a1a09cb016eff6`. The `--slow-control` option is diagnostic only. No ROM download is performed.

Run `python tests/test_builder.py --source /path/to/owner-source.sfc` for positive reproduction and preservation tests. Without `--source`, only invalid-input rejection tests run. The source ROM is not included in the repository.

## Investigation harness

Research scripts retain the staged investigation layout (`private/`, `source/`, `resources/`, and `repo/experiments/sa1-profile-runtime`). They are not a clean-install emulator package. The bsnes base is pinned to `78474e5d39f58872dc21aca18cf9eb583b147fe7`; passive observer changes/provenance live in `experiments/sa1-profile-runtime/source`. The staged sibling `sfc-bsnes-20261009` supplies upstream sources and compiled base objects. Build scripts document the additional frontend and optimized units. The immutable v7 frontend was used for final tests.

`run.py` defaults to the original bounded runner (one CPU, 2 GiB, 90 seconds). Uninterrupted checks explicitly select `run_continuous_bounded.py` via `CHOU_BOUNDED_RUNNER`, retaining one CPU and 2 GiB with a 600-second cap. No CI or external ROM acquisition is configured.

SA-1 builders, fixtures and gather modules are retained research only. They must not be substituted for the selected FastROM build. See `results/2026-10-16/chou-normal-play/FINAL_FASTROM_REPORT.md` and `SA1_SELECTION.md`.

# Chou normal-play performance checkpoint

This is an in-progress source/measurement checkpoint, not a release.

- `WORKING_STATUS.md`: outcomes, limitations and next engineering constraints.
- `attract-timing-summary.json`: original versus FastROM-v4 three-sequence timing.
- `sa1-isolated-summary.json`: 30 original/isolated-SA-1 combined-job comparisons, excluding transfers.
- `CHOU_FASTROM_SCOPE_AUDIT_2026-10-16.md`: independent finite static audit.

Source lives under `experiments/chou-normal-play`. It expects the exact owner-provided Japanese image in a private workspace, not in this repository. Builders fail on a source hash mismatch. `build_candidate4.py` creates the bounded experimental FastROM image. `build_sa1_fixture.py` creates a host-seeded isolated fixture only; it must never be supplied as the user's playable ROM.

The checkpoint scripts retain the investigation workspace layout: their directory contains `private/`, `source/`, `resources/`, and a `repo/` snapshot of `experiments/sa1-profile-runtime`. The disassembler references the pinned bsnes disassembler in sibling `sfc-bsnes-20261009/upstream`. A portable clean-room reproduction entrypoint and final package are still pending. The active probe uses the existing pinned passive observer core plus the supplied title-specific frontend; it does not install CI or download a ROM.

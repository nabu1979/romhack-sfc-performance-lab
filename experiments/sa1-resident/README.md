# Resident-state contract experiment

Self-authored research under GPL-3.0-only. Read the [result and limitations](../../docs/SA1_RESIDENT_CONTRACT_2026-10-09.md) first. This directory contains no game ROM, states, movies, raw value trace, generated ROMs or executables.

## Fixed dependencies and limits

- Yamabuki `be4edb712f5c7c0f9c9a8688085f1dd39f6f4843`, existing patches 0001–0012, then [0013](../../patches/0013-private-live-contract-observer.patch).
- Official Zig 0.16.0 Linux x86-64 archive SHA-256 `70e49664a74374b48b51e6f3fdfbf437f6395d42509050588bd49abe52ba3d00`.
- bsnes `78474e5d39f58872dc21aca18cf9eb583b147fe7`, passive hooks and build instructions in [bsnes-sa1](../bsnes-sa1/README.md). Reuse its core objects; compile/link the new frontend with the same flags. Do not substitute a different emulator/version.
- Every build/test/emulator process uses the existing fixed `run_bounded.py`: one selected core, nice +10, 90 seconds, 2 GiB address-space cap. No GUI/runtime network. Stop on a failed/capped run; never enlarge these limits automatically.

## Private workspace

Set `SFC_RESIDENT_WORK` to a fresh private directory; set `SFC_BSNES_WORK` to the previously prepared bsnes workspace (with upstream/, research/, build/). Put this research repository at `$SFC_RESIDENT_WORK/repo`, the patched Yamabuki at `yamabuki`, and the verified Zig distribution at `toolchain/zig-x86_64-linux-0.16.0`.

Create private/, resources/, evidence/, synthetic/. Copy `experiments/bsnes-sa1/research/run_bounded.py` to the workspace root. Set `SFC_RUN_TAG` to an explicit new attempt label. The runner refuses to overwrite an existing resource record.

Supply your own normalized Japanese game image as `private/gradius3-jp.sfc`, SHA-256 `47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043`. No download of a game image is provided.

1. Restore and build the baseline through patch 0012 using `build_yamabuki.sh`; preserve its executable as `.research-check/yamabuki-restored` before applying 0013. Existing source/materialization instructions remain authoritative.
2. `regenerate_anchor.py` uses the saved arrival recipe, one bounded process per segment. It stops if any expected movie/state hash differs. It creates private states and movies. Alternatively supply the exact final anchor named `private/bubble-cleared-120.state` and verify its published SHA-256; do not substitute a merely similar screenshot.
3. Apply 0013, build again with a new run tag, and run `run_contract.py 3`, then `run_contract.py 6` with distinct tags. All modes use anchored normal 1x, constant input, explicit skip 0, and the existing work/candidate recipes.
4. Run `analyze_contract.py`, `analyze_residency.py`, and `inspect_hot_kernel.py` through the same bounded runner. They read private trace/ROM files, enforce their supported subset, and emit aggregate evidence. The raw report has register/RAM values: do not copy it into this repository.
5. Run `build_layout_harness.py`. Then run `synthetic/check_resident_handoff.py` (all-GDMA job1-output shape), the same script with `hybrid`, and with `hybrid job2`, using unique run tags. Each contains A/off/A controls and full-state hashes.
6. Run `synthetic/check_reusable_handoff.py`. It performs two actual synthetic jobs per run, changed input/result checks, A/off/A, whole-WRAM non-output guards and an omitted-return negative control. The instruction stream is wholly self-authored; only the address spans come from game observations.

The one-shot job1-output template uses job2's observed eight-byte refresh shape as a **hypothesis**; it is not a first-job replay. The reusable fixture uses job2's shape twice; it is not the game's two jobs. Reproduction output preserves those row-specific identifiers.

## Validation and interpretation

The trace observer is diagnostic-only and excluded from serialization. Synthetic tests in 0013 cover normal/NMI identity, DMA ordering, single-read WRAM-port behavior and bounded storage. Six-frame A/off/A compares all ordinary report fields and full serialized state, not only the final OAM hash. The two windows must agree on underlying CPU steps/accesses and DMA descriptors.

The independent Python repository suite is run from the repo root:

    python3 -m unittest discover -s tools -p 'test_*.py' -v

Use the bounded runner around that command. This checkpoint fixes only the three obsolete recipe references in `test_assess_offload_budget.py`; the 118-test evaluation semantics are unchanged.

No total SA-1 game cost is produced. A conditional budget requires the actual relocated computation T, full ABI/launch/publish costs and contention for the same implementation and workload. Unknown terms remain unknown. See [manifest](../../results/2026-10-09/sa1-resident/manifest.json) for exact local evidence hashes and exclusions.

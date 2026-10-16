# Stage6 resident dispatch experiment (2026-10-16)

This is an independent, finite two-fixture experiment, **not a cold-boot/playable release**.
All game instructions/data come from the owner's exact Japanese source ROM at build time.
No SA1-Root/Vitor implementation is included. Existing OAM-v0.1 independent builder is reused.

## Build

Python 3; the comparison additionally requires NumPy. From this directory:

```sh
python3 tools/build_stage6_resident.py /private/gradius3-jp.sfc /private/resident.sfc
```

Expected source SHA256: `47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043`.
Expected output SHA256: `d444cec6b87b2d5020d89ca66fa7394598616cff4fc1dc516908d910e56d1b2e`.
Do not launch the resulting ROM from reset as a supported patch.

The frontend links the existing research-hook bsnes objects, pinned upstream
`78474e5d39f58872dc21aca18cf9eb583b147fe7`. Set `SFC_BSNES_WORK` to the
bsnes workspace with `build/0.o` through `32.o`, `SFC_KERNEL_WORK` to the
SA1 kernel workspace with `source/coprocessor.o`, and `SFC_BOUNDARY_WORK`
to the boundary workspace containing `upstream` and `source/cpu.o`.
These are the same objects used by the preceding residual harness.

```sh
python3 tools/build_stage6_resident_harness.py unique-build-record
SFC_UPDATE_POKE=1 python3 tools/run_bounded.py --record results/opening-resident-v9.resources.json -- \
  private/resident-probe /private/fast-clone-candidate.sfc source/stage6-resident-sa1.bml \
  /private/ipl.rom 600 private/opening-resident-v9 /private/inputs-fire600.txt \
  /private/tentacle-window1.state /private/resident.sfc
```

Run one emulator process at a time. Omit the final ROM argument for the control.
Dense fixture uses `clone-w2-base.state`. Use output names `opening-base-v7`,
`dense-base-v7`, `opening-resident-v9`, `dense-resident-v9` for the comparison's
supplied defaults; the version names identify evidence schema, not magic inputs.
Keep bounded-run records in `results`, a sibling of the `private` directory.
Run `python3 tools/compare_stage6_resident.py private --candidate resident-v9 --out results/comparison.json`. The published aggregate records bind the
actual inputs/executable used here. ROMs, IPL, fixtures and raw RAM/audio traces
are intentionally private, so reproducing runtime evidence requires those inputs.

Set `SFC_OBSERVER_OFF=1` for paired noninterference runs. This disables passive
traces/guards but retains the exact fixture migration and input interventions.
A zero-count observer-off run is **not** a passing guard result.

## Model and boundaries

At the first safe foreground `$0081C3` with busy clear and stack `$1DFF`, the
frontend swaps in the derived cartridge, seeds 128 KiB BW-RAM from WRAM once,
converts typed pointer banks/queued DMA descriptors, installs independently
written IRAM worker/mailbox code, and adjusts live DP. The old SA1 must be in its
idle loop before entering the worker. Migration is a test adapter, not a ROM
cold-start initializer. Its cost is excluded from steady-state measurements.

The SA1 executes the cloned `$00878E` game dispatch, including enemy and collision
passes, then `$008EF1` OAM generation. The SCPU waits in IRAM, reads resident data
for NMI/DMA/audio consumers, and retains the surrounding publication tail.
No per-update full-state copy is performed. SA1 multiplication uses a small
unsigned 8×8 adapter. SCPU hardware stack and SA1 stack are separate.

The low-RAM relocation inventory and PC/context allowlists are finite and
audited for these two traces. Unknown paths and HDMA activity fail observation;
these are not proofs for other stages, weapons, death, menus or arbitrary inputs.
Known HDMA paths would need further MMIO-address treatment before extension.

Invincibility fixture bytes `$0346/$0350` are set to 2 at each accepted update
in BOTH variants (`SFC_UPDATE_POKE=1`). This explicit intervention makes equal
update-number comparisons meaningful; it is not a natural unmodified playthrough.
See the dated report and machine-readable comparison for exact exclusions and
asynchronous audio timing differences.

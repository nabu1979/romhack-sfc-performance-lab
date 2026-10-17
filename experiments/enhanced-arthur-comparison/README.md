# Enhanced Arthur v1.1: dedicated comparison observer

Status: all four conditions completed and were compared on 2026-10-17 after recovery. Original and enhanced-normal:25 missing-update frames in demo2; v5 and enhanced-fast:3. See results/2026-10-17/enhanced-arthur-comparison/COMPARISON.ja.md. An interrupted v5 run is excluded; the successful attract-retry run was used.

## Inputs and authorization

Use only owner-supplied headerless Japanese rev0 original (SHA-256 514cfb608ef9107739795623973f18ff3aea48eb6c7509e63f957edd10e52378), supplied Enhanced Arthur v1.1 patch archive (SHA-256 ce1ffed2a23ef49bd2e2c3a54470f4ccf1ad4e6453f1b84a40aea87eb0ae80e2), and the project's published FastROM v5 builder. No game ROM or external patch is included here. Owner approved running the Japanese normal and FastROM enhanced versions on 2026-10-17.

IPL firmware is the 64-byte array from official libretro/bsnes2014 target-libretro/libretro.cpp, SHA-256 c95f88b299030d5afa55b1031e2b5ef2dff650c4b4e6bb6f8b1359436521278f. It is not distributed here.

## Rebuild

prepare.py records this recovery's exact local input locations. Adjust those paths when restoring elsewhere. It copies the existing approved sfc-sa1-partition-20261009/boundary/upstream tree and verifies all 8 base observer files against source/passive-bus-hooks-provenance.json before applying passive hooks. Original official bsnes revision: 78474e5d39f58872dc21aca18cf9eb583b147fe7. Source dependencies are from project commit bf7ce18c46cd1bafb4a437223c7d7281fd06640d. The checked base, not arbitrary latest bsnes, is required.

It reuses existing sfc-bsnes-20261009/build object files except CPU, SMP, DSP, PPU, coprocessor, WDC65816, SPC700 and frontend; those are rebuilt O2 into the dedicated directory. prepare.py only accepts a new upstream/output directory. Run the build once. Supply verified IPL to roms/ipl.rom, then run run_compare.py. Each condition cold boots for9600 continuous emulated frames, uses no controller inputs and no resume state. Enhanced variants each start with independent all-zero8192-byte SRAM. Per-process limits are1CPU, nice10,2GiB,600seconds. No runtime network.

## Observation

Observer source is derived from experiments/chou-normal-play/source/chou-probe-v7.cpp at pinned project commit above. Enhanced main update checkpoint is01:B2A8 vs original01:B223, confirmed by instruction pattern; yield01:A77E vs original01:A728. NMI observed at each ROM's actual vector. These are passive observations only. Fixed original kernel clocks in kernels.csv are NOT interpreted for Enhanced variants. Groups are separated by >100frame gaps; compare identical logical demo sequences, not the absolute frame of title/demo entry.

non_update_frames = last update frame - first update frame +1 - logical update count. This measures blank update intervals inside the demo, not total emulator FPS. Host wall time includes instrumentation and is not a speed result. Camera/mode/slot/OAM comparisons by logical update are used to check route correspondence. Different object/code-pointer hashes cannot establish a gameplay difference by themselves.

The probe can record legacy artificial-job tests but this comparison uses capture mode, maxCases0, no patches/pokes/fixtures or challenge inputs. No hardware claims, full-game completion, or stage4 boss verification are implied.

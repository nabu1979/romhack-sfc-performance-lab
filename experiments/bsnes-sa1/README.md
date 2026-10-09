# Pinned bsnes SA-1 transfer and contention probes

This is self-authored synthetic research, not a game port. No commercial ROM,
state, input movie, executable, or generated test ROM is committed. The generator
creates its own tiny programs locally. The private game inputs are not needed.

Upstream: https://github.com/bsnes-emu/bsnes/tree/78474e5d39f58872dc21aca18cf9eb583b147fe7

## Reproduce

Use a clean copy of this directory with Python 3, GCC/G++ and git available.
The recorded build used Python 3.12.14 and GCC 14.2.0, Linux, C11/C++17, -O0.
Acquire official bsnes into `upstream/` at exactly the revision above. This source
acquisition needs network access; the build and test programs do not use network
or any graphical frontend. Preserve upstream licenses.

```
python3 research/prepare_source.py
python3 research/build.py
python3 research/run_matrix.py
python3 research/check_repeat_observer.py
python3 research/check_pipeline.py
python3 research/run_bounded.py --record fixture-tests.json -- python3 research/test_fixtures.py
```

`prepare_source.py` verifies all 561 listed upstream Git blob hashes before
applying four passive observation hooks. `research/passive-timing.patch` is the
exact resulting difference. Its SA-1 counter can be disabled for matched-state
controls; the S-CPU getter only reads an existing counter.

The harness is a minimal custom `Emulator::Platform` using the upstream
`SuperFamicom::Interface` and complete stock core compilation units, including
unused coprocessors/SameBoy to satisfy stock dependencies. It does not link a GUI,
libretro frontend, archive loader, or game-specific implementation. The synthetic
SPC boot program is self-authored. Initial WRAM, I-RAM and BW-RAM values, SA-1 code,
and S-CPU WRAM polling code are explicitly seeded by the harness.

The matrix contains 69 cases, including 8 empty handshakes and one deliberately
write-protected I-RAM negative control. Only the DMA 576-byte case uses a 544-byte
return; its `n_return` makes this explicit. MVN cases use equal outbound and return
sizes. Timing intervals include the fixture's setup/markers; they are not isolated
hardware bandwidth constants. Payloads, source bytes and specified guard regions
are checked. The five A/off/A controls and four combined-pipeline A/off/A controls compare marker timing, all dumped memory,
and full upstream serialized state. Serialization happens after measurement;
upstream temporarily uses delayed sync during save synchronization. No bytes of
serialized state are masked.

`run_bounded.py` pins each child to one available core, adds nice +10, limits wall
and CPU time to 90 seconds, and limits each process address space to 2 GiB. Limits
are inherited by compiler children. `max_rss_kib` is an individual-child peak, not
aggregate process-tree RSS. Each compilation unit is a separate bounded command;
no single timed-out build is resumed or given a larger cap. `build.py` records
all commands and stops on failure. Existing execution records cannot be overwritten.
No cap was reached in the recorded runs. Optional numeric start/attempt arguments
exist solely for explicit source-error recovery; they are not automatic retries.

Configuration: CPU/SA-1 100%; CPU FastMath, PPU Fast, DSP Fast, Hotfixes and
Coprocessor DelayedSync all false; Entropy None plus explicit PRNG seed(0,0);
OpenMP not enabled. Fast PPU-only defaults are inert because accurate PPU is used.
SA-1 arithmetic readiness is not exercised or certified. Upstream immediately
computes SA-1 arithmetic results; documented readiness waits remain required in
any future arithmetic implementation. In contrast, S-CPU arithmetic edges are
modeled with FastMath disabled.

## Licensing and limitations

Self-authored harness/scripts and the patch are GPL-3.0-only, consistent with the
research repository. Official bsnes uses GPL-3.0; SameBoy and libco have their own
included notices. The verified upstream manifest records provenance; no upstream
source fork or binaries are redistributed here except the small GPL patch.

These are emulator-model measurements, not calibration against a physical SA-1,
a complete game implementation, or a claim that the game's observed address sets
are contiguous/live input sizes. See the main Japanese report for the conditional
budget and layout implications.

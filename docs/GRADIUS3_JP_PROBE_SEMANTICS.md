# Gradius III Japan: probe and busy-guard semantics

Audited 2026-10-08. The `$00829C`–`$0082BA` probe measures an accepted NMI's mode/game update and rendering preparation. It excludes the preceding PPU/DMA commit and ends before the busy guard is cleared. Direct observation of the intervening NMI's guard decision is stronger evidence of a skipped update than crossing a configured VBlank timestamp alone.

## Identity and reproducibility

- Headerless LoROM, 524,288 bytes; SHA-256 `47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043`.
- Static inspection used `tools/dis65816.py` from source commit `644ee02bac01e7666a451b9a61a0e59f1a1fe713`. The inspected timing, console, CPU, probe and disassembler files were unmodified in that checkout.
- For a CPU address `bank:address`, the inspected LoROM file offset is `(bank & $7F) * $8000 + (address - $8000)`. Begin at the entrypoints below and follow control flow; embedded dispatch tables are data, and instruction lengths depend on M/X flags. No ROM bytes or broad disassembly are included here.
- Trace corroboration uses the clean private `semantics-traces/six-frame.stderr`, SHA-256 `32f3ce734b3c4680d8b17393d418115143d506aef3e57cd0c0c312f37629554d`. It supersedes the earlier merged stdout/stderr trace. Raw ROM and trace remain private.

For example, the existing disassembler can inspect the handler using `python3 tools/dis65816.py "$ROM" 00 8223 A3 ''`. Its initial REP instructions establish both 16-bit widths. Inspect other entrypoints with the widths established by their callers, rather than treating a linear decode across tables or returns as executable code.

## Handler and measurement boundaries

All addresses below are CPU bus addresses; omitted banks are `$00`.

1. NMI `$8223` saves registers, establishes direct page `$0000` and data bank `$01`, and acknowledges `$4210`.
2. `$823C` reads `$1F2A`. Nonzero branches directly to the shared return path `$82BC`.
3. `$8241` reads the 16-bit `$003C`. Zero accepts the update; `$8250` writes `$0001`. Nonzero instead executes `$8245`–`$8248`, normalizing the guard to `$0001`, then jumps through `$824A` to `$82BC`. This rejected path does not execute the probe or increment its sequence.
4. Accepted entry updates scroll state (`$864B`), enters forced blank, applies remaining register state (`$85C1`), performs transfer work (`$97DC`, `$8554`, `$8E00`), configures HDMA (`$82C6`), restores display control, and reads joypads (`$892B`).
5. Start `$829C` is observed before STZ `$005C`. The call at `$829E` enters `$878E`; `$8792` increments 16-bit `$003A`, then `$87A1` dispatches on `$0032`.
6. Subsequent calls are `$8EF1`, `$9D7E`, `$9768`, `$9F19`, `$9265`, and `$86E1`.
7. End `$82BA` is observed before STZ `$003C`, not after it. Register restoration follows at `$82BC`; RTI is `$82C5`.

`$003A` therefore counts accepted mode dispatches modulo 65,536, including non-gameplay modes and paused gameplay. It is not independently a count of simulation steps. In the clean six-frame trace, all three observed starts have `$0032=4`, follow `$88DD` → `$B97B`, read pause flag `$0066=0`, and reach `$B984` (INC `$0078`), corroborating unpaused gameplay for those starts. The trace begins and ends inside work: it contains only two fully bracketed jobs, not three complete jobs.

## Rendering preparation versus commit

`$8554` configures OAM DMA from `$7E:3C00` (544 bytes) and CGRAM DMA from the WRAM buffer selected by `$0048` (512 bytes), then starts both channels at `$8596`. `$8E00` drains queued VRAM work, including DMA initiated at `$8E47`. These are before start `$829C`.

Inside the probe, `$8EF1` constructs the next OAM buffer at `$7E:3C00`/`$7E:3E00`. Its contents are consumed by the next accepted handler's OAM transfer. A busy-guard rejection occurs before that commit preamble as well as before the next gameplay dispatch.

The two fully bracketed jobs in the clean trace give these elapsed master-clock intervals:

| Interval | First complete job | Second complete job |
|---|---:|---:|
| `$829E` → `$82A2`: mode/game dispatch call | 400,516 | 287,496 |
| `$82A2` → `$82A6`: OAM preparation call | 225,862 | 224,422 |
| `$829C` → `$82BA`: complete probe | 631,178 | 521,596 |

These caller-PC intervals include call/return costs and any nested interrupt overhead; they are not exclusive function cycle totals. In the first job, the OAM interval is approximately 35.8% of the bracket. Describing the entire bracket as pure simulation logic would be misleading.

Other tail descriptions are inferred from operations, not original symbol names: `$9D7E` processes indexed animation/copy state machines; `$9768` performs incremental data preparation; `$9F19` processes alternating indexed slots; `$9265` transforms buffer data; `$86E1` services the SPC command queue without spinning on an unacknowledged command. These are not claims of exhaustive semantic reconstruction. Some subwork intentionally alternates or cycles across ticks; accepted-NMI cadence does not establish every subsystem's intended cadence.

## Alternative skip and wait causes

- `$003C=$80` is an intentional synchronization state. `$86D7` stores it; `$86DA`–`$86DD` loops while its sign bit remains set. The next NMI's nonzero-guard path changes it to `$0001`, releasing the wait. A nonzero-guard observation alone must not classify this path as computational overrun.
- `$1F2A` protects a short main-loop queue-claim operation. `$9995` sets direct page `$1F00`; `$99B0` writes `$2A=1`, and `$99B8` clears it after claiming/clearing `$2C`. This is distinct from the active NMI's `$003C` guard.
- Auto-joypad busy polling at `$892F`–`$8934` is before the probe. Main-loop SPC acknowledgement polls at `$9A6C` and `$9A91` are also separate from the usual bracket.
- The clean six-frame trace reaches none of `$86D7`, `$86DA`, `$99B0`, `$9A6C`, or `$9A91`. After completed handlers, execution returns through `$81C3`/`$81C7` to `$9995`, finds no queued `$1F2C`, and returns at `$9A49`. That idle polling is outside the completed probe intervals.

## Timebase and actual readiness test

These paths refer to the separately reconstructed Yamabuki source: `src/core/timing.zig`, `src/core/console.zig`, `src/core/cpu/wdc65816.zig`, and `src/core/work_probe.zig`. This research repository stores the [guard-stage source identity](../metadata/upstream/UPSTREAM-GUARD.json) and [observer patch](../patches/0005-guard-and-candidate-evidence.patch), not a root `src/` checkout.

- The inspected NTSC model uses 21,477,272 master cycles/second, 1,364 cycles/scanline, and 262 lines/frame: 357,368 cycles, approximately 16.639 ms, per scheduled frame. With 224-line output, VBlank begins at scheduler line 225. This is the emulator's timebase, not a claim of measured hardware timing.
- `Observer.onPc` runs immediately before an actual opcode executes. `Observer.onVBlank` assigns the first subsequent VBlank using its scheduled `line_start`, while retaining the later observed CPU clock. Whole-instruction/DMA overshoot remains observable.
- `Console.stepScanline` records that boundary before setting NMI pending. `Cpu.setNmi` grants a running CPU one further instruction before interrupt service. The handler then executes its prologue before reading `$003C` at `$8241`.
- Consequently, completion at `$82BA` before the nominal edge is not exactly equivalent to clearing the guard before the next handler checks it. Near-edge results require the guard/interrupt trace: the marker is before STZ and interrupt delivery is delayed.

For the first complete trace job, start clock is 2,294,992,010 and end clock is 2,295,623,188: 631,178 cycles, approximately 29.388 ms. The intervening NMI reaches `$8243` with A=`$0001` at clock 2,295,324,836 and takes the rejected path. The old update is still active; that NMI performs neither the commit preamble nor another gameplay dispatch. This directly establishes busy-guard update skipping for the observed job, beyond a configured-deadline comparison.

## Scope of the conclusion

The static control flow and clean trace support accepted gameplay/render-preparation work overrunning an intervening NMI acceptance opportunity in this scene and emulator. The companion longer guard/probe comparison can establish the count and association of refusals across its own observation window. This note does not extrapolate two complete trace jobs to every reported job, equate the 160-byte result projection with all object/render/audio state, validate every mode or wait path, calibrate real hardware, or establish SA-1 conversion feasibility.

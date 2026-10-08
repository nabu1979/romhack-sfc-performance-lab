# Gradius III Japan: OAM preparation dependencies

Audited 2026-10-08, without conversion or new emulator execution. `$00:8EF1` is a useful candidate for a dependency measurement: it has a compact rendering-preparation call tree and a known DMA consumer. This is not an SA-1 suitability verdict. Shared WRAM, persistent OAM state, transfer cost, and synchronization remain material dependencies.

## Evidence identity and limits

- Source: `644ee02bac01e7666a451b9a61a0e59f1a1fe713`; the existing worktree has separate uncommitted research changes. The CPU, profiler, SA-1, and disassembler files inspected here match that source.
- Headerless 524,288-byte Japan ROM SHA-256: `47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043`.
- Existing private six-frame trace SHA-256: `32f3ce734b3c4680d8b17393d418115143d506aef3e57cd0c0c312f37629554d`.
- Existing private 120-frame legacy routine report SHA-256: `d8e8b01c3018d4190470ad5980da1cf16ca59c6902bc13639bb8db42f828b6bb`.
- Static inspection used the repository's `tools/dis65816.py`. Address derivation used the ROM operands, executed PCs, pre-instruction D/DB/X/Y/P, and actual M/X widths from the existing trace. It did not execute the ROM. Derived byte sets below exclude instruction fetches, call-stack traffic, and asynchronous interrupt execution. They describe two complete calls, not all game modes or valid inputs.

See [probe semantics](GRADIUS3_JP_PROBE_SEMANTICS.md) for accepted-NMI boundaries, busy-guard behavior, and the timebase. No ROM bytes, disassembly listing, or raw machine state accompany this note.

## Call tree and memory roles

`$8EF1` calls `$9020` and `$9028`, with their order selected by a bit of accepted-update counter `$003A`. Both paths enter `$9080` and use the shared body through `$9194`. `$9028` can call `$9080` for separate slot ranges when its type checks at `$00:0ED0` / `$00:11D0` match. These are distinct entry paths into overlapping code, not disjoint function-size ranges to sum. No further callee outside this closure was found.

The closure has no explicit PPU/APU/DMA-register operand or register-service callee. No effective MMIO or cartridge-RAM data access occurs in either complete observed call. The second call is interrupted by a rejected NMI, whose `$4210` access belongs to that interrupt, not the rendering call tree. A universal MMIO-free proof would still require valid sprite-pointer bounds: indexed bank-$03 reads are ROM in the observed calls, but an arbitrary corrupted index can address a different region.

| Region | Role and evidence |
|---|---|
| WRAM `$0200–11FF` | 64 object slots, stride `$40`. `$9084` reads each slot's word at `+0`; nonzero entries also read words at `+2`, `+4`, `+$0A`, `+$0E`. The closure does not write these records in the observed calls. `$9028` separately reads type words at `$0ED0` and `$11D0`. |
| WRAM `$003A`, `$0066`, `$0078`, `$0092`, `$0094`, `$12F8` | Counter/flag inputs, read as words on the observed path. `$0094` selects the tail-building behavior; `$003A` also controls object-range ordering. These names describe usage, not original symbols. |
| WRAM `$0000–001F`, `$00FC–00FD` | 34 distinct bytes written as temporary pointers, coordinates, loop limits, and attributes. D is `$0000` in the observed calls. Their caller-visible liveness after return is not proved by this audit; do not automatically discard their copy-back or ABI obligations. |
| ROM, bank `$03` | Indexed sprite descriptors and chained descriptor pointers. `$90AE`, `$90BA`, `$90C4`, `$90DF`, `$911D`, `$9155` are relevant data-read sites. `$90DF` uses `$02:FFFF,X`, including a bank carry, so operand bank alone is not the effective-address classification. |
| ROM, bank `$01` | Small effect/attribute tables read on the `$0094` tail path, beginning at `$80AA`, `$80AC`, `$80CA`, `$80D2`. |
| WRAM `$3C00–3DFF` and `$3E00–3E1F` | 512-byte low OAM table and 32-byte high table. DB is set to `$7E` for construction, then to `$01` before return. Both complete calls write all 544 bytes. Read-modify-write operations build the high table. |
| WRAM `$3D80–3DFF` | Crucially, the observed `$0094` path reads these 128 prior-frame bytes before first overwriting them. `$8F93–$901F` updates this part of the buffer using prior contents and effect state. The OAM result is not a function of current object records alone. |

Each observed call has the same distinct WRAM dependency counts:

- 641 bytes read and 578 bytes written, with substantial overlap. These are distinct-address counts, not bus traffic totals.
- 576 bytes read before that invocation's first write: 432 object-field bytes, 16 other input bytes (including the two type-check words within the object range), and 128 prior OAM bytes.
- 578 written bytes: 544 OAM bytes plus the 34 temporary bytes above.
- The 432 object-field bytes comprise 64 two-byte slot-presence/pointer reads and 38 active slots with four additional two-byte fields each.

These counts are an observed semantic working set, not a universal transfer budget. Packed inputs, an unchanged-address shadow, or persistent shared storage have different placement and transport requirements. Snapshotting only active fields requires preserving the activity/ordering decisions. Keeping prior OAM resident requires proving its other writers and consumers.

## Consumer, ownership, and deadline

`$8554` programs S-CPU DMA channel 0 to read `$7E:3C00`, length `$0220` (544 bytes), to `$2104`. It launches OAM and palette DMA at `$8596`. This commit precedes the next accepted probe. The 120-frame report independently records 59 channel-0 arms at that source/size. This establishes a consumer outside the candidate even though the candidate itself has an empty DMA list.

The stock busy guard prevents the next NMI's commit preamble while the prior update is active. A synchronous offload must finish its required return/copy-back before the guard is cleared. An asynchronous design needs an explicit ready/generation protocol before that DMA reads the buffer, a stable object-state snapshot, preservation of the old OAM input, and a policy for scratch/register state used by the S-CPU. Relocating output without updating or feeding the S-CPU consumer would break the existing source-address contract. Double buffering is a design option, not an established property of this routine.

The first observed deadline miss cannot be repaired by accelerating only this call at its current position:

- Intervening busy-guard refusal: clock `2,295,324,836`.
- OAM caller marker `$82A2`: clock `2,295,392,558`, already 67,722 cycles later.
- OAM caller interval: 225,862 cycles of the 631,178-cycle probe. Removing the entire interval still leaves 405,316 cycles, exceeding the model's 357,368-cycle nominal frame.

The second call starts before its intervening refusal and lasts 224,422 caller-interval cycles; it includes nested NMI overhead. Its deadline relationship is different. Neither call interval is a calibrated SA-1 compute estimate or an exclusive function-time total.

## Existing evidence that can be reused

The legacy 120-frame report has 58 calls each to `$8EF1`, `$9020`, and `$9028`, empty own MMIO/DMA lists, and shared WRAM annotations. Their own footprint upper bounds are respectively 1,280, 2,816, and 3,584 bytes. These are overlapping page bounds, not quantities to add. The own-time values are 2,875,148, 3,804,952, and 6,189,288 cycles; `$8EF1` inclusive time is 12,898,032. Treat them as legacy ranking/attribution evidence, not substitute physical job timing. Zero reported stack resets and dropped routines help interpretation but do not remove these semantic limits.

Reusable source components:

- `work_probe.zig` and the console's before-opcode boundary: activation/return clocks and association with actual guard decisions.
- `profile.zig`: live call/interrupt context, own MMIO registers, DMA arming provenance, WRAM canonicalization, page unions, overflow flags, and entry direct-page context.
- `usage_map.zig`: executed instruction widths and per-site effective-address classes. Its final-target width marking helps decode direct accesses; it still omits pointer-fetch accesses.
- `console.zig`: separate CPU/GDMA/HDMA counters, plus DMA source, target register, direction, and byte length at arm time.
- `sa1gen/offload.zig`: explicit shadow placement, mailbox, and call-tree constraints can become named candidate blockers without invoking conversion.

Two existing report limitations matter. `Profiler.noteAccess` attributes only to the top call frame and receives only the last data-read/write address retained for each instruction. Thus an `exact` footprint is exact for that retained-address set, not necessarily every accessed byte. Also, `wramShared` detects page overlap among code rows with self time; it is neither a producer/consumer proof nor an exhaustive DMA/other-core sharing analysis. The `$8554` row's single counted WRAM byte and high-byte-only MMIO entries illustrate why these cannot supply byte-accurate transfer sizes.

## Smallest useful next measurement

Add one bounded, read-only activation observer for `$8EF1` and its actual return, using the same anchored scene. Record complete data-access bytes with read/write direction and ancestry, distinguish interrupts from descendants, and canonicalize through the actual mapper. Collect first-read-before-write sets, written sets, output hashes, and first subsequent outside readers/writers. Correlate the 544-byte DMA source read and actual guard decisions to the producing invocation. Keep ROM/state payloads private; emit counts, regions, site addresses, hashes, coverage limits, and overflow flags.

The existing two-call trace derivation is a useful expected check: 576 first-read bytes, 578 written bytes, persistent `$3D80–3DFF`, no candidate MMIO, and one interrupted call. Extend the observer through the next accepted commit to resolve temporary-byte liveness and output ownership. Cover the alternative `$0094` and `$9028` branches before claiming a complete dependency manifest.

Only after the dependency contract is stable should an SA-1 cost experiment measure input gathering/copying, dispatch and register marshaling, placement-specific compute, output publication/copy-back, and waiting. The generator's hard-coded marshal heuristic is not such a measurement. The current `sa1.zig` explicitly omits bus-conflict arbitration for shared ROM/BW-RAM/I-RAM, so an emulator result also needs that limitation attached and cannot alone establish hardware benefit. `sa1_potential` remains `unknown`.

# Experimental OAM-only live bridge: independent read-only review

Reviewed 2026-10-16, approximately 21:51–21:56 UTC. Target: `build_sa1_oam_live.py`. Latest source snapshot inspected had SHA-256 `a971d2bfa5231d0e1e63f25c27ef446ccc3d5e794594696db770e75b9b020fdb`. The parent may subsequently change this file. This review neither executes the builder nor edits the candidate, harness or gather module.

## Findings first

1. **Found and reported an interrupt race in the initial current-mask shadow.** A hardware `$420C` store followed by a separate shadow store can be interrupted; the interrupted outer store can overwrite the interrupt handler's newer shadow. This could admit a borrowed channel despite a different actual mask.
2. **The replacement monotonic ever-enabled latch addresses that race.** The current stub is PHP / TSB `$321B` / PLP / STA `$420C` / RTS, at the two original nonzero enable stores. It requires the established M8/DBR0 handler context. TSB is a single instruction; OR updates cannot lose bits to a CPU interrupt, and the latch is set before actual enabling. Only boot clears it. STZ hooks are removed. Combined with the current next-mask guard, this is conservative: using channel 6 even once permanently disables its borrowing until reset.
3. **A low sprite-source/list-alias case is still outside the justified closure.** The reviewed gather accepts frames anywhere in the 64 KiB source bank. Because the worker changes active list pointer words by OR `$6000`, a sprite frame that overlaps those list words would see changed data. Add a conservative source-region guard, e.g. frame starts at or above `$2000`, for the first live scope. All 30 observed frame starts satisfy this. The existing synthetic gather tests validate the gather's specified behavior; they do not establish whole-kernel alias equivalence for this case.
4. No additional concrete context, DMA-direction or mailbox-ordering bug was found in the inspected main path. This is not a release approval or proof over all game states.

## CPU ABI

- The bridge saves original P before REP changes widths, saves full A including hidden B, then X/Y, D and DBR. Temporary PHP/PHB pushes are balanced.
- It establishes D0/DBR0 for gather, descriptors and I-RAM access, and rejects unsupported original D/DBR or width flags before offload.
- The known original callers execute in native mode. There is no separate E-mode guard; this is a caller-contract assumption, not a general callable API.
- Normal return restores original D/DBR and the worker's A/X/Y/P result. Fallback restores input A/X/Y/P/D/DBR and jumps to the original high-mirror OAM entry. It does not restore input result registers on a successful job.
- The existing JSL return frame is left intact, so the actual caller bank, including a high mirror, is preserved naturally.
- Gather clears decimal mode for its address arithmetic; the worker reloads captured P before the original OAM kernel, and both return paths restore the appropriate P.

## Worker and memory separation

- Worker idle/preparation D0/DBR0 addresses I-RAM mailboxes. Group preparation switches DBR40 while keeping D0, so its temporary direct word `$20` is I-RAM, distinct from CPU gather scratch at I-RAM `$220` and above.
- Count/list data are in BW-RAM. The group-offset table is read long from I-RAM `$07F0`; X advances in words. Active pointers are bounded low-WRAM values, so OR `$6000` equals adding the intended bias.
- Before kernel execution, the worker restores DBR0, sets D6000, loads original input A/X/Y/P, and calls the relocated OAM block at `$0400`.
- The early OAM LDX is correctly translated to `$6374`; internal DBR40, swapped PHB/PHD ordering, player D bias, scratch D and eleven near-call relocations match the prior isolated design.
- Kernel output mailbox stores are absolute under restored DBR0, so D6000 does not misdirect them. D returns to zero before the next request loop.
- Stack top `$01EF`, mailboxes `$0200–027F`, descriptors `$0280–037F` for the configured 64 descriptors, kernel `$0400–061F`, worker `$0700–07EF`, and table `$07F0–07FF` do not overlap. The worker asserts its size bound.
- S-CPU BW input copies target bank40, not I-RAM; low scratch input cannot overwrite the worker stack/code.

## Bootstrap and mapping

The bootstrap replays the replaced native/stack setup, establishes D/DBR and SA-1 protection/window registers, clears its mailbox region, copies the I-RAM image, releases the SA-1 and waits for its ready flag before returning to original reset `$008117`.

In the local bsnes SA-1 ROM mapper's default mode, bank20 source `$20:8400` addresses the appended image at file `$100400`, and CPU `$A0:8000` addresses the appended boot region. The 2 MiB image mirrors `$80–9F` onto the preserved first MiB, so existing `$81/$82` FastROM code aliases remain intact. MVN uses source20, destination00 and leaves DBR00 as intended.

This expansion changes the original 1 MiB mirrors in banks20–3F/A0–BF. A complete game mapper claim still requires demonstrating that original dynamic pointers do not depend on those old aliases. The live/control pair shares this map/bootstrap, so comparing both against the original baseline remains necessary.

The bootstrap changes temporary reset registers, including hidden A high after MVN. Along the decoded original resume path, the low accumulator is overwritten immediately, X/Y before use, and full A is loaded before its next meaningful 16-bit use. Original reset clears `$420D` later; the existing FastROM enable hook remains in place after those clears.

## DMA6 and interrupts

- Input mode `$80`: B-bus `$2180` reads original WRAM and writes A-bus bank40 BW-RAM. Output mode `$00` reverses that flow. Address/length registers and the `$420B=$40` trigger select channel6 consistently. Every transfer initializes all three WRAM address bytes.
- NMI does not use channel6 for GDMA, but its HDMA bookkeeping reads `$4362/3`, writes `$4368/9`, and writes `$436A=1`. IRQ writes the next HDMA mask without modifying that descriptor.
- With the ever-enabled bit6 and next-mask bit6 both clear, the channel has not been activated since boot. This avoids the initial design's unreadable-current-mask ambiguity. `$1F2F=0` excludes the known NMI object-motion path; `$1FAE=0` fixes the descriptor-reset branch used by restoration.
- Epoch `$02C4` is saved before descriptor snapshot. The bridge restores descriptor registers before checking the epoch; if changed it canonicalizes `$4368/9` from saved original `$4362/3` and `$436A=1`. This matches the prior proposed order. An NMI arriving afterward reads the already-restored original pointer and writes the same canonical values.
- The counter comparison assumes fewer than 256 NMIs per job and no other producer modifying `$02F0` or the borrowed descriptor while the CPU is suspended. Those assumptions need bounded timing tests.
- No original `$2180–2183` use was identified in the previously audited NMI/IRQ execution scope. The old cursor is not readable/restorable from those registers; every-transfer initialization and access logging remain important.
- The worker records its result before setting completion and asserting SCNT's CPU flag. S-CPU clears the prior flag at `$2202` before incrementing the request, then polls `$2300` bit7. CPU SA-1 IRQ enable remains off, so completion polling does not send the original IRQ handler an unexpected SA-1 interrupt.

## Remaining test obligations

- Apply and re-test the low-source alias admission restriction, or prove exact alias handling.
- Exercise NMI between every save/setup/restore boundary, including the two-byte HDMA pointer restoration and epoch comparison. Verify channel0 is untouched and channel6 registers have the expected original/NMI-derived values.
- Observe the monotonic latch across scenes that enable channel6; once set, successful offload count must stop increasing until reset.
- Check sparse/empty lists, blinking/inactive Arthur, repeated and overlapping frame descriptors, source wrap rejection, descriptor/byte-budget fallback, and all worker outputs versus original OAM.
- Compare both mapper/bootstrap control and live candidate to the original by logical update, not only by same video frame once timing diverges. Include full OAM, scratch/global closure, A/X/Y/P/D/DBR and publication.
- Measure real gather, DMA setup, copy, wait, IRQ/HDMA and restore costs. The present gather does not deduplicate/coalesce descriptors; the 4,000-byte ceiling is an input bound, not a demonstrated performance admission threshold.

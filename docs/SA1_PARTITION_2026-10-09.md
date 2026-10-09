# Gradius III: actual combined partition and resident state

Research date: 2026-10-09. Current requested title scope ends at Gradius III. This is independently derived from the user's supplied Japanese game data and our observers. No existing game-port implementation is used.

The fixed source anchor was regenerated from the existing stage-select/invincibility preparation recipe and matched its saved hash. It is not an unmodified natural-play capture; see [anchor provenance](SA1_RESIDENT_CONTRACT_2026-10-09.md). This qualification also applies to the sampled jobs used here.

## Decision at this checkpoint

The sampled scene has strong evidence of CPU-side update overrun. A concrete SA-1 proposal now executes the two sampled wide-plus-OAM jobs with matching logical results, register boundaries and instruction paths. Real transfers, synchronization, DMA-register preservation and CPU return are included. The resident state needed by the second job also survives correctly. A controlled-phase continuation executes the original retained tail, clears busy, accepts the next PPU-triggered NMI and consumes all expected DMA bytes. These results support **high improvement potential for this concrete proposal and sampled jobs under the pinned emulator conditions**.

This is materially stronger than a hypothetical 2×/3× CPU estimate, but it is still pinned-emulator and sampled-execution evidence. No whole-game port, 58-job SA-1 replay, visual/audio equivalence, or real-hardware timing result is claimed.

## What causes the observed skips?

The earlier [guard evidence](GUARD_AND_CANDIDATE_EVIDENCE_2026-10-08.md) and [game semantics](GRADIUS3_JP_PROBE_SEMANTICS.md) remain the cause evidence:

- Across 58 paired updates, CPU-only 2× changes busy-rejected jobs from 58 to 4 and rejection events from 61 to 4. Paired results match, the baseline repeats, and peripheral clocks stay nominal. This measures CPU instructions plus CPU-owned memory access, not arithmetic alone.
- No GDMA or HDMA occurs inside those paired active-update brackets. GDMA precedes dispatch in an accepted NMI; more GDMA in the faster model reflects more accepted updates. HDMA is absent throughout that capture.
- The intentional $003c=$80 synchronization path is distinguishable from a busy update. The long capture has no such writes; the clean six-frame trace does not enter the intentional-sync, queue-claim or SPC-acknowledgement spin paths.
- PPU sprite/tile limits are a separate visual-loss mechanism. Per-line scene overflow has not been measured. Buffer equality does not mean overflow-free rendering, and the existing PPU tests do not model those limits slowing CPU execution.
- The narrower OAM-only 2× proposal improves elapsed time but retains all 58 busy-rejected jobs. In 27 original jobs rejection already occurred before OAM preparation began.

## Concrete memory/code proposal

The full six-frame trace contains 71,823 instructions and 80,721 byte events; two wide/OAM pairs are complete. The selected instructions span 1,736 static sites and 39,385 dynamic instructions. The private source contracts and [address census](../results/2026-10-09/sa1-partition/address-audit/address-mode-census.json) bind this analysis to exact trace hashes.

Keep the game code in mapped ROM. Use D=$6000 for the low-WRAM BW-RAM window, retaining ROM data bank $01 and translating full-WRAM bank $7e to BW-RAM bank $40. The finite address audit produces 83 length-preserving operand sites/changed bytes: 51 low-WRAM absolute sites, 16 long sites, 13 indirect-pointer sites and 3 bank-load sites. Another 27 full-WRAM-bank access sites retain their operand and are served by the translated DB value. All observed bank-carry cases are checked. No proposed changed byte is read as data in the full observed trace.

The complete selected code covers 3,685 unique instruction bytes, so an all-I-RAM placement is inappropriate. The measured proposal instead places a self-authored 27-byte multiply adapter and synchronization/register mailboxes in I-RAM; sampled game computation remains in ROM. The source's packed unsigned 8×8 multiply is replaced by two zero-extended SA-1 operands, preserving A and P, with six explicit SA-1 cycles after the trigger. Official bsnes computes the result instantaneously; this wait is a code-level constraint, not hardware validation of arithmetic latency.

## Same-job measurements

All cycle counts here are master cycles. Original CPU numbers exclude separately observed nested NMI work. Rows retain their own source job rather than borrowing a different job's transfer cost.

| Case | Original CPU selected work | SA-1 isolated compute |
| --- | ---: | ---: |
| First wide | 399,526 | 132,300 |
| First OAM | 225,800 | 74,630 |
| Second wide | 287,434 | 98,462 |
| Second OAM | 223,432 | 73,868 |

Both jobs match all expected logical writes, translated A/X/Y/P/D/DB/S/E boundaries, and original execution paths after removing exactly the known multiply-adapter instructions. Combined computation includes the 18-cycle interpartition JSL: 206,948 for job 1 and 172,348 for job 2.

The first job reads 1,506 initial bytes, writes 1,091 unique bytes and exposes 633 bytes to later CPU/DMA consumers: CPU 25, OAM 544, palette 8, tile 56. The second job reads 1,706, writes 1,293 and exposes 634: CPU 28, OAM 544, palette 2, tile 60. The earlier 544-byte synthetic template does not represent either complete return shape.

| Interface test | Input copied | Return copied | CPU interface cycles |
| --- | ---: | ---: | ---: |
| First job, all writes, one-shot | 1,506 | 1,091 | 324,222 |
| First job, observed consumers, one-shot | 1,506 | 633 | 297,302 |
| First job, consumers + DMA context + real RTL + rearm | 1,506 | 633 | 298,260 |
| Reusable/resident fixture, first invocation | 1,506 | 633 | 298,452 |
| Reusable fixture, second invocation with full reseed | 1,706 | 634 | 275,584 |
| Resident fixture, second invocation with fresh-byte merge | 8 | 634 | 182,958 |

The two second-invocation rows use the same sampled job, but differ in declared data initialization/retention. First-invocation values also differ slightly with fixture phase/layout; they are not a pure method-only delta. Cold boot/readiness and code installation precede these measured function intervals. Function RTL is included; the caller's JSL is not.

The old first-job frozen ceiling T+H≤326,350 gives 28,090 cycles of arithmetic margin for the 298,260 context row. This is a conditional old-schedule comparison, not an observed live deadline. Do not subtract the second job's 182,958 from the first job's budget.

## Timing calibration: explain refresh explicitly

Longer same-core S-CPU calibrations initially differed from the source emulator. A passive counter shows that every difference equals official bsnes's 40-master-cycle DRAM-refresh charges:

| Case | Source CPU | bsnes S-CPU | Counted refresh | Difference after refresh |
| --- | ---: | ---: | ---: | ---: |
| First wide | 399,526 | 411,606 | 12,080 | 0 |
| First OAM | 225,800 | 232,600 | 6,800 | 0 |
| Second wide | 287,434 | 296,114 | 8,680 | 0 |
| Second OAM | 223,432 | 230,192 | 6,760 | 0 |

The counter changes neither prior full serialized states nor measured instruction behavior. It explains this sampled discrepancy; it does not certify either emulator against hardware. Future deadline claims must use one complete timebase, including actual refresh, interrupts, transfers and contention exactly once.

## Retained state and ownership

A single powered worker processes both jobs with request sequence 1 then 2. Only eight observed outside-produced bytes are merged before job 2: $0020–21, $0028–29 and $004e–51. Its 1,706 actual entry bytes match: 454 from prior candidate output, 1,244 cold/earlier values and 8 fresh values. Of the 454 retained bytes, 318 were never exported to the CPU after job 1. No second full-input reseed, worker reset or state restoration occurs in this test.

The initial union has 1,890 bytes. Actual CPU copying into BW-RAM costs 103,172 cycles, reported separately and not silently amortized away. Host materialization of the initial private snapshot has no emulated cost. The first invocation conservatively recopies all 1,506 inputs inside its measured interval.

An ownership check found a real initial fixture defect: whole-bank helper installation conflicted with original DMA sources. Even its occupied 15,928-byte span at $7f0000 overlapped 768 DMA-source bytes. The fixed fixture installs only 15,928 bytes at $7f8000–$7fbe37. That exact span and the declared CPU stack have zero observed CPU data, conservative instruction-fetch or DMA-source overlap in six frames. The rest of the bank is not padded or overwritten. This is sampled ownership, not a universal free-space claim.

## Actual retained tail and next-NMI consumer

The [boundary experiment](../experiments/sa1-partition/boundary/README.md) uses the complete trace-consistent WRAM snapshot. Reconstruction checks all 47,610 original WRAM data/stack reads, with zero mismatches. It preserves the original NMI stack above the caller and installs only 7,071 authored helper bytes at $7f8000–$7f9b9e, outside the sampled CPU/DMA uses.

This fixture deliberately starts from a cold, forced-blank PPU and stub SPC. It waits for Vblank rise/fall. Polling exits at master cycle 357,416 (v=0/h=48); a separately identified 364-cycle prefix leads to interface entry at 357,780 (v=0/h=412). The prefix includes caller setup/JSL and is not hidden inside the interface cost. Cold boot, worker readiness, initial snapshot materialization and code placement precede this boundary; they are not charged as recurring per-job work.

| Observed boundary | bsnes master cycle |
| --- | ---: |
| Interface starts | 357,780 |
| Interface returns, after 298,276 cycles | 656,056 |
| Original tail starts after 32-cycle trampoline | 656,088 |
| Original busy-clear completes | 661,048 |
| Next accepted NMI handler begins | 664,348 |
| Original next-wide caller reached, before executing it | 683,740 |

The **3,300-cycle clear-to-handler interval** is measured, positive and phase-specific. It is not exact NMI-edge slack or the old frozen-budget margin. Original tail-entry-to-clear takes 4,960 cycles: 4,800 source CPU cycles plus 160 counted refresh cycles. No assumed 5,852-cycle remainder is substituted.

All 186 original tail/restore/RTI instructions and the executed 92-instruction ordinary-main-loop prefix match PCs and architectural registers. The faster completion makes the next NMI interrupt a different point in that loop than the historical slow run. The saved flags and interrupted stack depth therefore differ; the next caller is five stack bytes deeper. The 334 next-NMI prelude PCs and its work-register ABI match, with that explicit phase-dependent stack difference. This is not equality of the entire historical trajectory.

The real next NMI transfers exactly **1,112 bytes**, with every source address, PPU target and byte compared: OAM 544, palette 512, tile 56. Palette includes 504 unchanged anchor bytes plus the 8 candidate-written bytes. The 608 candidate-produced DMA bytes and the 1,112 total DMA bytes describe different sets and are not interchangeable.

Observer A/off/A has identical full RAM and serialized state. Final guards check all BW-RAM, I-RAM except $01d5–$01ef, and full CPU WRAM except the actual used stack $1de6–$1dff, accounting for source writes in the executed tail/main-prefix/prelude. Removing only the original busy-clear instruction still completes computation but produces no expected DMA or next-wide caller within four frames. That expected negative exit is not a resource timeout.

This closes the selected job's actual consumer boundary on one modeled clock and complements the two-job resident dataflow test. It does not make the controlled launch phase representative of all original dispatch phases, demonstrate normal whole-game input/audio/video evolution, or calibrate hardware.

## Verification and negative controls

- Observer A/off/A preserves complete serialized core state and memory results in the finished tests; on/on timing is identical.
- Every BW-RAM byte is checked. Full CPU WRAM and I-RAM checks exclude only explicitly declared private stack slots and account for authored code/mailboxes.
- DMA0 $4300–$4306 is preserved, including distinct seed values on the reusable calls. This does not prove arbitrary DMA internal-state preservation or reentrancy.
- Omitting one required returned byte is detected despite successful completion and correct SA-1 results.
- Restoring the wrong DMA control byte is detected despite correct consumer results.
- The WRAM-port address is deliberately exclusive scratch; the sampled trace has no $2180 access. No general shared-port safety claim is made.

## Reproduce / evidence

See [the experiment guide](../experiments/sa1-partition/README.md), [aggregate results](../results/2026-10-09/sa1-partition/), [resident dataflow detail](../experiments/sa1-partition/resident-chain/README.md), and [earlier kernel checkpoint](SA1_KERNEL_2026-10-09.md). Raw ROMs, private traces, values, generated game fixtures, dumps and binaries are deliberately absent. GPL notices and pinned upstream provenance remain intact.

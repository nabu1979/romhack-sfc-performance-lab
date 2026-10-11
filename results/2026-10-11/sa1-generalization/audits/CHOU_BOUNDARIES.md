> 保存時注記: これは実行前の静的監査です。後のkernel実測は SA1_FOUR_TITLE_GENERALIZATION_2026-10-11.md と live-case-results.json を参照。

# 超魔界村 JP: 共通 SA-1 runtime に載せる有限候補の read-only 棚卸し

Date: 2026-10-11 UTC. No repository changes, ROM patches, emulator runs, or prior human port source reuse were performed. This document is a static analysis and saved-evidence inventory, not proof of SA-1 execution or full-game correctness.

## Useful result first

Use the original 40-byte routine at CPU $01:8593–85BA (exclusive end $01:85BB) for the smallest second-title test of the shared worker / mapping / transfer / ABI / oracle machinery. It initializes the OAM construction state, has no subcalls, and has exactly 44 bytes of RAM writes and no game-data RAM reads. This is a runtime portability experiment, not a speedup candidate.

The existing 119 jobs are not 119 offload-ready ABI samples. Their probe spans $01:B1A0 → arrival at $01:B229, calls many routines, and hashes only 256 bytes at $7E:F100. The actual NMI OAM DMA is 544 bytes from $7E:F100 through $7E:F31F. The saved capture includes HDMA and is not a proof of a CPU-only region or an authentic crowded playable scene.

## Verified source and provenance

- Source ROM: `privateな正規化ROMディレクトリchou-makaimura-jp.sfc`, owner-provided original. Headerless 1,048,576 bytes.
- ROM SHA-256: `514cfb608ef9107739795623973f18ff3aea48eb6c7509e63f957edd10e52378` (independently matched before static parsing).
- Source routine file offset: `$008593`, length 40. Routine SHA-256: `14ec694597e86a7ee5fd7627a2d6f999cb8b4244c58995b1b7bf03bb4f8b84ce`.
- Repository evidence fixed at `b421c00`, `checkpoints/second-title-portability-2026-10-08/`.
- Saved report SHA-256: `6af89245c83f5eeece69b5aa0384126df8e7392e47d4997c3521545f1dc734d6`, independently rechecked after fetching its exact bytes.
- Read-only decoder names/modes were taken from the already local fixed bsnes `processor/wdc65816/disassembler.cpp`. Byte lengths and M/X propagation were independently constrained by a finite CFG. No commercial code bytes are reproduced here.

## Exact first candidate contract: $01:8593

### Entry and return

- Native mode E=0 is required. X flag=1 (8-bit indices) is required; otherwise the two-byte LDX immediate is decoded differently. Reject E=1 or X16.
- M may initially be 0 or 1 because the first instruction is REP #$20. Routine exits M8.
- For the title-preserving implementation, D=$0000 and DBR=$00 are required. The routine does not set either. The direct writes use D+$42 and D+$44; absolute writes use DBR.
- Actual caller signature at $01:B1BE is JSL $018593; next PC $01:B1C2. Its immediately preceding code explicitly constructs A=$0000 and TCD. A second static caller is $01:802D; next PC $01:8031. No other raw JSL byte signatures to this target were found in the 1 MiB source, but this is not a universal reachability proof.
- RTL return, no JSR/JSL/JMP subcalls, no PHP/PHD/PHB, and no local stack data operations. The sole data-stack read is RTL's three-byte return address. The routine does not switch stack or scheduler.
- At entry-after-JSL S=s, RTL consumes three bytes and exits S=s+3 (modulo native 16-bit stack). Compare against caller-side entry S when making a complete-call oracle.
- For E0/X8/D0/DBR0: exit A=$0080 including hidden high byte, X=$00FE, Y unchanged, D unchanged, DBR unchanged, E unchanged. M=1/X=1, N=0/Z=0; C/V/D(decimal)/I preserved. PBR/PC follow the supplied RTL return.
- These are static instruction-semantics conclusions, not captured game-register images.

### Complete RAM effects, no input data dependency

Writes total 44 distinct bytes:

- $00:0042–0043 = $0000 (little-endian word)
- $00:0044–0045 = $0008
- $00:0344–0345 = $0080
- $00:0374–0377 = zero (two words)
- $00:0379–037A = zero (one word; $0378 is intentionally untouched)
- $7E:F300–F31F = zero (16 word stores; X starts $1E and steps by -2 through $00)

On the original S-CPU D0/DBR0, the first 12 bytes are WRAM aliases. There are no loads from game RAM, ROM tables, MMIO, indirect pointers, arithmetic units, PPU/APU ports, or DMA registers. Instruction fetch and the required RTL stack are separate inputs. Preserve all non-output bytes and ABI state.

### Minimal relocation

With SA-1 D0/DBR0 and scratch data placed in its low I-RAM, change only the bank operand of the STA long,X at original PC $0185AA: routine-relative offset $1A, $7E → $40. This redirects the final 32 output bytes to BW-RAM $40:F300–F31F. The internal BPL remains correct at any copied code base because it is relative. No absolute call targets or ROM tables require relocation.

Place the routine, shared mailboxes, and stack outside I-RAM $0042–0045, $0344–0345, $0374–0377, $0379–037A. A worker must marshal outputs from both I-RAM and BW-RAM; a BW-only copier will miss 12 bytes. Validate the stack and code intervals for overlap; do not assume the existing Gradius $6000 direct-page convention.

Mapping D0/DBR0 is a profile choice. A different profile could rewrite the direct and absolute addresses explicitly, but such a transformation is not established here. No PHD/PHB ordering problem exists in this 40-byte routine.

## Validation states and stopping boundary

The public 119-job JSON does not contain input CPU registers, full WRAM, call-boundary state, or per-byte reads/writes. It cannot directly supply two real $018593 entry states. If original private states are unavailable, capture two actual calls and freeze each pre-call register/stack/full-RAM image before claiming a real-job differential check. An independently booted bsnes trajectory would be a new observation, not reproduction of the old Yamabuki anchor.

For finite shared-runtime tests:

1. At minimum, compare S-CPU execution of source bytes against SA-1 execution of the one-bank-relocated bytes on two explicitly labeled fixtures. Poison every output byte differently first; use different preserved Y/C/V/D/I and a nontrivial return-stack value. M8 and M16 entry states are both structurally legal, while X must remain 8.
2. Compare all 44 outputs; the unchanged $0378 gap and adjacent sentinels; all remaining I-RAM/BW-RAM; A including B, X/Y/D/DBR/P/S; and return destination.
3. Include a negative control that omits the bank relocation or the I-RAM output copy. Do not count an unsupported E1 or X16 fixture as a valid title state.
4. Report synthetic versus game-captured fixtures separately. A two-case synthetic success can establish shared-core portability for this original kernel, but is not a live-game hook or title acceleration result.
5. If extracting existing marker windows for subsequent investigation, useful saved anchors are job 0 (frame 1800 start master clock 643593888, 204902 elapsed MC), job 59 (frame 1859 start 664672262, max 259006 MC), and job 30 (frame 1830 start 654309480, min 189736 MC). These clocks are whole marker-window starts, not the kernel entry. Replay and an instruction-boundary observer are needed to obtain kernel state.

## Interrupt/publication and mapper constraints

- Original reset $00:8108, native NMI vector $00:81F7, native IRQ vector $00:83A4.
- NMI increments $02C4, turns HDMA off via $420C, and reads $0379 at $00821F. If nonzero, $008224 onward configures DMA0 for 544 bytes from $7E:F100 to PPU $2104, triggered at $00824F. It also performs other PPU/APU/HDMA work. Preserve these CPU-owned effects.
- The selected init routine clears $0379/037A near its beginning. The outer main-work path eventually INCs $0379 at $01:B223. Deferring that early clear until SA-1 copyback can change what an interrupt observes. A live hook requires an explicit publication protocol or proof of a safe interrupt phase. A no-interrupt kernel fixture does not close this race.
- IRQ reads $4211/$4212, then restores HDMA via $420C and writes $4200. Do not move it to a generic worker.
- The original main scheduler at $01:A6AB onward owns per-slot stacks and uses indirect dispatch; $01:A728 saves context and yields through that scheduler. The probe ends before the yield call at $01:B22C. A broad marker window is not a normal callable RTL ABI.
- Original ROM is LoROM, 1 MiB, mapper byte $20, ROM-only cartridge type $00, no declared SRAM. Header and input identity are title-specific. Gradius's injection at file $080000 would overwrite existing Chou ROM content. Any game-ROM generator must choose independently verified extension space and preserve all existing banks/vectors; a new SA-1 board/RAM header is not a mere universal byte toggle.
- SA-1 can compute this small kernel without MMIO because its data locations are deliberately split between I-RAM and BW-RAM. That is not permission to execute arbitrary original low-WRAM/PPU accesses under unchanged addressing.

## Other candidates, not selected for this checkpoint

### $01:84C3–8592: 208-byte culling/list construction

Finite static CFG: 90 instruction sites, 90 M/X states, 208/208 bytes covered, no subcalls. Starts PHP/PHD, forces M16/X16, iterates 52 records of stride $41 with D from $047D through $1170. Reads per-record flags/type/position fields at DP+$00/$08/$10/$1F/$22 and camera words $15DD/$15E1. Reads ROM tables in original DBR0 bank at $A4E9 onward and $A531–A550. Initializes and updates list counts $13D1–13E0, list cursors $13E1–13F0, scratch $0000–0003, per-object flag words, and pointer-list memory at $11B1,Y. Exact valid-state list index bounds require further value/range validation.

DP relocation needs data-pointer normalization: TDC at $01856C stores D itself into the list. Changing D by +$6000 without normalizing this value corrupts the logical list pointers. This is title-specific transformation logic, not something the common ABI can infer. PHP/PLP preserve original P; PHD/PLD preserve D, DBR is unchanged. No direct MMIO operand in the closed static graph, but addressing validity still depends on DBR and table/index ranges.

### $01:85BB–87DA: 544-byte OAM construction

Finite static CFG: 258 instruction sites, 258 M/X states, 544/544 bytes covered, closed calls to $018673 and $01868E. Reads object/list state, camera, $02C3 phase, object graphics records in $7E via dynamic Y, and ROM table bytes at $01:87DB–87E4. Writes low scratch and $7E:F100–F31F. Dynamic source spans have not been captured, so the Gradius finite input-copy manifest cannot be reused.

Hidden ABI dependency: PHD then PHB are paired with PLD then PLB, not reverse order. With original D=0/DBR=0 this restores zero; with translated D=$6000 or nonzero DBR it recombines saved bytes. Specifically, after balanced inner calls, PLD yields ((D_in & $FF) << 8) | DBR_in and PLB yields D_in >> 8. This requires an explicit adapter or strict original-context precondition. Object-list pointers and TCD-generated D also need coherent translation. The init routine does not have this issue.

Neither broader routine has been executed or relocated in this audit. Do not label these offload-ready based on complete byte coverage alone.

## What the old 119 jobs actually establish

- 120 sampled intervals, 119 complete marker jobs, one unfinished final job, one explicitly excluded unknown-start prefix. No invented start/length for the prefix.
- Marker PC observation is before instruction execution; end PC arrival does not execute the end instruction.
- Result projection is only $7E:F100–F1FF (256 bytes), not all 544 OAM bytes and not whole RAM. 116 distinct result hashes among 119 complete jobs.
- Complete-window GDMA=0 but HDMA=494 MC in every job, total 58786 MC. Complete CPU sum 24626282 MC; total elapsed 24685068 MC. Full capture also includes GDMA outside selected windows.
- All 119 met the configured next-VBlank deadline (margin 80128–148508 MC), but the game-update and deadline semantics remain unvalidated.
- $02C3 is an 8-bit slot-scheduler count, $02C4 a separate NMI count. Never combine them into a u16 update sequence.
- Anchor is frame 1800 / scanline 0; SHA deacd63bcdc837bf02be50894e5b62bf490fb1cd7507ad57b369839b2d7c34c8. 120-frame zero-input movie SHA b53a0c0133c43fccbb0ddd2daa1f566b4f5ecb3fbceeba082ea368b3c4441f7e. Explicit --skip 0 is required; skip300 yielded zero samples despite exit status 0.
- Saved visual assessment was HUD with black playfield in both renderer modes. Player control/crowded target scene/independent emulator compatibility were not verified. Timing cause and SA-1 benefit stay unknown.

## Fixed source links

- https://github.com/nabu1979/romhack-sfc-performance-lab/blob/b421c00/checkpoints/second-title-portability-2026-10-08/README.ja.md
- https://github.com/nabu1979/romhack-sfc-performance-lab/blob/b421c00/checkpoints/second-title-portability-2026-10-08/recipes/probe-prefix-recipe.json
- https://github.com/nabu1979/romhack-sfc-performance-lab/blob/b421c00/checkpoints/second-title-portability-2026-10-08/NUMERICAL-RESULTS.json
- https://github.com/nabu1979/romhack-sfc-performance-lab/blob/b421c00/checkpoints/second-title-portability-2026-10-08/reports/probe-prefix.json

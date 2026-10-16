# Additional bank-$01/$02 code-mirror audit

Date: 2026-10-16 UTC. Read-only engineering audit, with local analysis artifacts only. No candidate ROM, probe, shared builder, or repository source was modified. Source SHA-256: `514cfb608ef9107739795623973f18ff3aea48eb6c7509e63f957edd10e52378`.

## Recommended finite additions

1. Finish coverage of the already-audited bank-$01 collision helper at the five actual JSL sites below.
2. Add the closed animation, fixed-point movement, DMA-descriptor, distance-test, and RNG helper entry groups. Their exact observed-callsite bank operands are in `closed-helper-census.json`. These are small, auditable code-only changes, with modest measured-work-based savings.
3. Add three fresh scheduler roots: `$019C86`, `$019CE0`, `$019DE5`, at file bank-byte offsets `$00FF3B`, `$00FF3F`, `$00FF43`, changing `$01` to `$81`.
4. Add two actual bank-$02 cleanup reentries, file `$00E265` and `$00E283`, changing `$02` to `$82`. Four additional observed cleanup exits and three trivial flag-leaf calls are separate optional groups in `bank2-tail/candidate_groups.json`.
5. Do not infer a whole-bank proof or force saved low-bank task frames high. The low collision-tail remainder in a resumed original state is partly expected saved-control context, not missing patch coverage.

These are static recommendations for a separately validated candidate. This audit ran no new game execution or semantic-equivalence experiment.

## What the profiles actually measure

`candidate4_seedplay600` resumes `idle3600.state`, an original low-bank state. Therefore its task-zero B/C/F routines and some persistent object tasks continue low. In contrast, the cold-start `candidate4_attract7800` profile shows task-zero B/C/F routines already executing in `$81`.

`original_v4play600` completed 599 main updates in 600 output frames; `candidate4_seedplay600` completed 600. This route is already close to the display refresh cap. The one-update difference is not strong evidence against useful CPU savings, but it is also not evidence of substantial slowdown improvement. A naturally slowdown-heavy route, or useful-work deadline/slack measurements, is needed for that claim.

Profile clocks are attributed whole-instruction costs, including timing effects; they are not isolated ROM fetch costs. The projections below count only two master clocks per observed opcode/operand byte fetched from an eligible fast mirror, at unchanged instruction counts. They exclude timing shifts, extra game work, and indirect-table-read savings. They are neither wall-time speedups nor a promise of extra updates.

## 1. Five extra collision-call operands

All five are real observed instruction PCs from the original-run profiles, and all targets lie inside the already-audited `$01A3ED–$01A6AA` closure.

| Caller CPU | Target CPU | File bank-byte offset |
|---|---|---|
| `$01D05B` | `$01A52B` | `$00D05E` |
| `$01D2C1` | `$01A4E8` | `$00D2C4` |
| `$01D92B` | `$01A4E8` | `$00D92E` |
| `$028F8A` | `$01A559` | `$010F8D` |
| `$02F333` | `$01A559` | `$017336` |

Change only the bank operand `$01 → $81`; retain the original opcode, target word, DBR, D, and data operands. This fills a verified omission rather than expanding the collision proof.

## 2. Closed bank-$01 helpers

`closed_helpers.py` explores both branch outcomes with REP/SEP width propagation and a finite near-call return stack. It rejects unresolved indirect or external code transfers. It is a deliberately scoped verifier, not a general 65816 decompiler. Entry widths here are the title's M8/X8 calling convention; runtime source traces confirm those widths at the high-cost entries. No claim is made for malformed, unsupported entry states.

| Group | Audited code and long-entry scope | Instruction sites | Low clocks in v4 seedplay600 | Eligible fetch saving on that stream |
|---|---|---:|---:|---:|
| Animation | `$018451–0184C2`; entries `$8451,$8459,$847E,$8480,$8482,$84A7,$84AF` | 68 | 741,236 | 73,968 |
| Fixed-point movement | `$0187E5–018922`; explicit entry list in JSON | 161 | 1,493,432 | 184,068 |
| DMA descriptor preparation | Entry `$018E73`; closure `$018E70–018EE0` | 60 | 835,796 | 116,580 |
| Distance tests | Entries `$0192E6/$019302`; closure ends `$01931D` | 26 | 437,848 | 58,128 |
| RNG | `$018422–018450` | 19 | 50,030 | 7,614 |
| Total | | 334 | 3,558,342 | 440,358 |

The original profile's high-count direct callers include:

- Animation `$018459`: `$028FBF` (1,523 calls), `$01D13B` (546), `$02F2D3` (370); `$0184A7`: `$01D0C3` (252).
- Movement `$0188E1`: `$028F01` (771), `$01E2C6` (532); `$0188B7`: `$029017` (378), `$01DD45` (290).
- DMA descriptor `$018E73`: `$028FC3` (1,523), `$01D0DC` (599).
- Distance `$0192E6`: `$029124` (880), `$028DD6` (156).

The JSON includes all observed original-callsite instruction PCs, exact file offsets, target words, current bank operands, and selected per-run call counts. A count of zero in the three displayed profiles does not mean an unvalidated byte match: those sites came from another original-run profile. Patch only a chosen bounded group, checking the original ROM identity, JSL opcode, target word, and bank byte.

### Helper safety contracts

- No helper closure contains PHK, stack-relative addressing, TSC/TCS/TSX/TXS, BRK/COP, RTI, a long code transfer, or unresolved indirect code flow.
- Movement, distance, and descriptor helpers do not manipulate DBR or D. Animation explicitly pushes the original DBR, loads literal `$7E` for WRAM data, and restores DBR on every path that changed it. The early-exit paths do not consume the caller's stack. Preserve that literal bank and its balanced PHB/PLB sequence.
- RNG's PHA/PLA pair saves the seed byte; it is balanced and never reaches the JSL caller bank. Near JSR/RTS in the closures use only the unchanged 16-bit return word.
- There are no explicit hardware arithmetic or other MMIO accesses in these closures. DMA descriptor preparation only writes the original RAM descriptors and counters; NMI remains the hardware publisher. Keep publication ordering and all descriptor bytes unchanged.
- All DBR-relative and explicit-long data references remain original. Code mirroring does not authorize a DBR conversion or data-bank rewrite.
- Do not accidentally include `$018E59` under an M8 helper contract: it has an M16 entry. The recommended `$018E73` closure does not reach it.

## 3. Three additional scheduler tasks

Roots: `$01FF38 → $019C86`, `$01FF3C → $019CE0`, `$01FF40 → $019DE5`.

Change file offsets `$00FF3B/$00FF3F/$00FF43` from `$01` to `$81`. `task_roots.py` establishes a finite union of 149 instruction sites and 311 width/call contexts. The only long edges are:

- Original `$01A728` yield: saves/restores P, X/Y, D, DBR and retains the full JSL return address.
- Original `$01A717` task termination.
- Original `$018053` sound-command queue helper, which leaves M/X unchanged.

There is no PHK, stack-relative access, indirect code flow, DBR/DP replacement, or explicit MMIO in this union. The local PHX/PLX pair brackets the sound-command helper; it does not reinterpret a return bank. Scheduler yields return into the high mirror via the natural saved `$81` bank, preserving the original task/data semantics.

The v4 attract7800 stream attributes 1,599,900 master clocks to these still-low sites, with 235,098 eligible fetch clocks. The seedplay600 route does not execute them. Fresh-task tests are required: a low-bank suspended task will stay low until it finishes/restarts unless its existing control state is rewritten, which this proposal does not do.

## 4. Return-bank and interrupt review

### Coroutine near-return words

- `$01EC63/$01EC66` pull a two-byte near return into object DP+$39/$3A. `$01ED3F–ED45` pushes the two bytes in reverse order and RTSes.
- `$01EDB3/$01EDB6` uses the same pair, reconstructed at `$01EE6C–EE72`.
- `$01EF4A/$01EF4D` uses the same pair, reconstructed at `$01EFD1–EFD7`.
- `$02812E/$028131` stores a near return in DP+$27/$28; `$02813D–8143` reconstructs it.

These saved words have no bank byte. A BRK/COP suspension in between saves the actually executing bank in the ordinary object context, so the later RTS uses that same executing bank. Code mirrors preserve the near targets. These mechanisms are not, by themselves, a reason to reject mirroring.

Other inspected paired PLAs in player code (`$01CEB6–CEB7`, `$01D1CD–D1CE`, `$01D290–D291`, `$01D2A2–D2A3`, `$01D571–D572`, `$01D8D5–D8D6`, `$01DE68–DE69`, `$01E16F–E170`, `$01E266–E267`, `$01E27E–E27F`) discard a near-return word before a state transfer. They do not consume a saved bank. This is a local mechanism classification, not full player-root CFG approval.

`$018D78–8D7A` discards three bytes, including a long-return bank, then JMLs `$0281B5`. The possibly changed A byte is overwritten by the cleanup's object bookkeeping before meaningful use. `$0281FF` can skip its arithmetic when object field+$2B is zero, but subsequent `$0281C0` still loads new A before the cleanup uses it.

### BRK/COP saved bank is control state

Bank-zero `$008AEC` establishes M8/X8, sets object scheduling bytes, then switches M16 and pulls the native exception frame in two words into DP+$02 and DP+$04. The saved PBR is DP+$05. It is not scalarized or compared here. `$0282B4–82BC` later reconstructs the two words and RTIs. High PBR bits remain a valid alias representation of saved control flow.

The original-run PC census found no executed bank-$01/$02 stack-relative instruction and no executed PHK. Observed TSC/TCS-style stack switching is limited to the already-described scheduler paths. The known raw PHK-byte classifications in the prior FastROM audit remain relevant; raw byte absence/presence is not a CFG proof.

Task-zero DP+$05 accesses at `$01B616/$01B708/...` are a separate record layout: traces show D=$1500 or $152A, and the enclosing code steps records in `$1500–1561`. They are not reads of object saved-PBR bytes. Do not normalize arbitrary DP+$05 locations as bank aliases.

NMI `$0081F7–83A3` saves the interrupted context and RTIs after restoring it; IRQ `$0083A4–83C1` likewise restores its local A/DBR and RTIs. Inspected handler paths do not pull, compare, or rewrite the hardware-saved interrupted PBR. Both handlers remain in bank zero; their timing and ownership are not expanded by these proposals.

### Remaining limit

The complete player root `$01D090` and all bank-$01/$02 object-state graphs were not proved closed. They contain state-indexed near dispatch, saved-PC-word rewrites, yielding state transfers, and unobserved branches. No PBR-as-scalar bug was identified in the inspected mechanisms, but that does not certify a blanket bank flip. Full-state comparisons must normalize only proven valid saved-control-bank locations, and preserve raw hashes/evidence so normalization cannot hide unrelated damage.

## 5. Bank-$02 findings

The independent tail report at `bank2-tail/REPORT.md` details the proposed cleanup groups and exact boundary evidence.

- Minimal two bank bytes: `$00E265/$00E283` for JML `$0280D2`.
- Additional observed cleanup bytes: `$00E938/$01B913/$01CD6E/$01CEF0`, targeting `$0280D2` or `$0281B5`.
- Optional tiny flag-leaf calls to `$02F9E0`: `$013758/$013766/$016757`.
- The seedplay600 low `$02FDxx` hotspot has no observed direct long-call entry. It is reached through near JSRs from low-bank resumed object tasks. A JSR has no bank byte to change.
- Native v4 cold attract has fully high tail execution in some chunks, with later low paths reappearing. The cleanup group can remove genuine reentries, but its benefit must be measured on matched cold routes.
- Raw JMLs `$02D372/$02D418 → $02FD7C` target an RTS routine. Such a JML mirror would change the bank in which a later near RTS continues; include the caller continuation in its proof before using it. They are excluded.

## 6. Hardware math and test requirements

The existing arithmetic wait audit remains sufficient for these finite additions: the closed helper and task unions contain no hardware math operation, and all explicit multiply/divide waits remain unmodified. Source bank `$01` math helpers retain four NOPs for multiplication or eight NOPs for division. FastROM changes fetch duration but not the number of CPU wait cycles. No broader indirect-MMIO claim is made.

For a new candidate, retain exact byte assertions and checksum handling; run both matched cold starts and original-state resumes. Confirm target entry-bank coverage, valid coroutine return contexts, original game-state transitions, audio sample stream, OAM, and DMA publication behavior. Use a naturally slowdown-heavy scene or per-update work/deadline evidence for a slowdown-reduction claim. Do not count faster scheduler idle polling as gameplay acceleration.

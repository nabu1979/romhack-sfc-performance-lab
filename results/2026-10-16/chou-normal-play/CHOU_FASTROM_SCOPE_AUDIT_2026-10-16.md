# Chou Makai-Mura JP: bounded FastROM scope audit

Date: 2026-10-16 UTC. Independent read-only ROM/code audit. No candidate ROM, harness, shared source, or existing report was modified. This report contains addresses, transformations, contracts, and limitations; it does not contain a ROM image or copied routine payload.

## Recommendation

1. Keep the three closed rendering kernels as the conservative baseline: init `$01:8593–85BA`, culling `$01:84C3–8592`, and OAM construction `$01:85BB–87DA`. Execute their existing ROM mirrors in bank `$81`; preserve every data address, D, and DBR.
2. The next particularly strong helper candidate is the collision/terrain-lookup cluster `$01:A3ED–A6AA`. Its internal code-flow closure is much smaller than an entire object engine, and its observed cost is substantial.
3. Task-zero entry mirroring and the object-dispatch continuation are useful separate experiments. Their scope and saved control-bank differences must remain explicit. They are not covered by the small-kernel proof.
4. Do not infer a global relocation proof from a successful route, an absence of PHK, a raw byte-pattern scan, or unchanged screenshots. Do not accelerate scheduler polling merely to reduce its measured CPU instruction cost.

## Inputs and method

- Owner-provided, headerless 1 MiB source: `chou-normal-20261016/private/source.sfc`.
- Independently verified SHA-256: `514cfb608ef9107739795623973f18ff3aea48eb6c7509e63f957edd10e52378`.
- Existing contracts read: `repo/docs/CHOU_PUBLICATION_STATIC_AUDIT_2026-10-11.md` and `repo/results/2026-10-11/sa1-generalization/audits/CHOU_BOUNDARIES.md`.
- Opcode names/addressing modes checked against the local bsnes WDC65816 disassembler. Width-sensitive paths were checked with REP/SEP transitions and actual instruction-PC evidence where available; raw linear decoding across subroutine returns or tables was not treated as a valid CFG.
- Local CPU memory implementation confirms that high-bank ROM accesses use 6 master clocks rather than 8 when MEMSEL/FastROM is enabled. This does not accelerate WRAM or change the clock of all CPU operations.
- Profiles read directly: `private/runs/boot600.profile.tsv`, `faststart1200.profile.tsv`, and `original_v3rush600.profile.tsv`; selected existing WRAM snapshots were also read.
- No external ROM, graphics, binary, or prior human hack implementation was fetched. The public hack/disassembly references later supplied by the parent were not needed for these findings.

## 1. Reset enablement and code-cave boundary

The header mapping byte at file `$007FD5` is originally `$20`. Advertising FastROM with `$30` is not sufficient: the original reset loop writes zero to `$420D` through its indexed store at `$00:8124`, beginning with X=`$0D`. Preserve that reset behavior.

A minimal proposed enablement hook is:

- Replace the original write at CPU `$00:81DB`, file `$0001DB`, with a same-bank subroutine call.
- Suggested stub address: CPU `$00:8C90`, file `$000C90`.
- The stub first performs the displaced write to `$02F1`, then writes the same A value to `$420D`, then returns to the original continuation `$00:81DE`.
- The original immediately preceding code establishes M8 and A.low=`$01`. The two writes do not alter flags. Balanced call/return preserves A/X/Y/D/DBR/P/S at the continuation, apart from the intended hardware MEMSEL state. Original initialization stores and their relative order are retained.
- The hook requires 3 replaced bytes and a 7-byte stub. This is a transformation description, not an included patch payload.
- Recompute header checksum/complement after any ROM change. No ROM-size change is necessary for this proposal.

Spare-space evidence is deliberately bounded: `$00:8C90–A2FF` is a verified 5,744-byte run of filler, and the inspected boot profile has no instruction execution in that interval. This is not a universal proof that no dynamic ROM data read, DMA source, or checksum routine can ever touch it. A stronger unused-space claim requires read-address/source coverage or a title-specific layout proof.

Do not equate every filler run with unused bytes. The run beginning at `$01:FF76` overlaps the final operand byte of the preceding infinite-loop instruction at `$01:FF74–FF76`.

Expanding a 1 MiB LoROM is not a zero-risk alternative: it can change the contents of previously mirrored bank aliases. A size extension needs its own mapping/read-domain argument.

## 2. Three closed rendering kernels

The verified original long-call bank-byte offsets are:

| Kernel | Original caller CPUs | File offsets to change `$01` to `$81` |
|---|---|---|
| Init `$018593` | `$01802D`, `$01B1BE` | `$008030`, `$00B1C1` |
| Culling `$0184C3` | `$018035`, `$01B20F` | `$008038`, `$00B212` |
| OAM `$0185BB` | `$018039`, `$01B213` | `$00803C`, `$00B216` |

The OAM builder's calls to `$8673` and `$868E` are near JSRs. Their existing code executes in bank `$81` automatically when entered through the mirror. Internal relative branches and near returns also remain in that bank. Explicit ROM data references such as `$01:87DB` remain unchanged and therefore retain their original data access timing.

Do not change DBR to `$81`. In particular, the known OAM PHD/PHB versus PLD/PLB ordering quirk requires the original D=0/DBR=0 contract. Code-only mirroring does not introduce that problem, whereas a blanket DBR conversion would.

The publication sequence is untouched: early clearing at the original init call, original foreground work, and original per-caller flag publication. No gate is hoisted, combined, or replaced.

## 3. Reset, NMI, IRQ, and scheduler entry banks

- Reset vector target: `$00:8108`.
- Native NMI vector target: `$00:81F7`.
- Native IRQ vector target: `$00:83A4`.

These vectors contain 16-bit addresses and enter bank `$00`. A high-bank interrupt body requires an actual bank-zero trampoline; there is no bank bit in the vector to toggle. Leave all three entry paths unchanged in the limited-kernel candidate.

NMI explicitly establishes D=0 and DBR=0 and later restores its saved context. IRQ also establishes DBR=0 for its I/O. Their original MMIO, HDMA, DMA, and control timing remain relevant even when foreground computation is accelerated. Mirroring interrupts is a separate timing change.

`$01:A6F5` dispatches through RAM `$003F/$0040`. Reset initializes the high pointer byte to `$FF`, so a fresh task first enters the same-program-bank trampoline page `$FF00`. The 29 trampolines at `$01:FF00–FF70` contain explicit long targets in original banks `$01`, `$03`, and `$04`.

Consequently, mirroring only the scheduler entry or its yield routine does not mirror the actual jobs. Fresh jobs immediately follow their explicit long targets; resumed jobs restore their saved long-return bank. Faster idle polling is not evidence of reduced game slowdown.

## 4. Task-zero main-state option

The exact task-zero root is `$01:FF00 → $01:A87C`. Its bank byte is file `$00FF03`; changing only that byte to `$81` seeds the existing task-zero state machine in the fast mirror while leaving scheduler and other task roots unchanged.

The root eventually loops at `$01:A91E` and uses the near dispatch at `$01:A923`, indexed by twice `$0278`. Table entry `$01:A930` points to `$B19D`, the main-update state for `$0278=4`.

The main state begins with pause processing at `$B14B`, then executes the known `$B1A0` work. It returns by near RTS at `$B255` or `$B26C` to the dispatch loop. Its 21 direct near-call targets are:

`B14B, B2DF, C681, B912, B6CB, B86E, C062, B5AF, F722, B271, B46D, F6E9, CC1B, C8A7, B658, B96E, B9A8, B4EF, BDB8, B2D6, B2B1`.

Mirroring the root therefore includes the task-zero menu, transitions, setup, and other states; it is not a patch limited to the main-update routine.

Bounded hazard assessment:

- Every raw PHK byte in bank `$01` was classified as an operand byte, not a PHK instruction. The nine locations are `$0195E8`, `$01A26D`, `$01B19E`, `$01B921`, `$01CA66`, `$01DAB5`, `$01DDAB`, `$01DDB9`, and `$01E2BF`.
- No PBR-as-scalar dependency was identified in the inspected main-state path. The inspected small-offset stack-relative patterns were operands of other instructions, not reads of a saved PBR.
- Near calls/returns naturally stay in the current mirror. Existing long helpers keep their original banks and return through the high caller bank saved by JSL. A long yield to original `$01:A728` similarly resumes through the stored `$81` return bank.
- Stack manipulation does exist elsewhere in bank `$01`. `$018D78` discards a long-return frame before entering cleanup at `$0281B5`; the consumed bank temporarily reaches A but is overwritten before meaningful use in the inspected cleanup path.
- Object-coroutine code such as `$01EC63` stores a 16-bit near-return address in DP+$39/$3A and later reconstructs an RTS. Those paths were not promoted into a proof of the complete task-zero or object-handler graph.
- Explicit long exits can return execution to a low-bank mirror. This may reduce acceleration without necessarily changing logic.

Conclusion: a reasonable separately tested experiment, with no identified PBR-specific break in the bounded main path. This report does not claim a complete all-state task-zero CFG proof.

## 5. Bounded object-dispatch option

The original object engine entry is `$02:821B`. Candidate bank-byte offsets for its two known long callers are file `$008034` and `$00B1CB`, changing `$02` to `$82`.

That entry alone is insufficient to retain high-bank dispatch. The native BRK/COP context-save path stores P/PC/PBR into object DP+$02–05 and then exits through `$00:8B01 → $02:827A`. Changing its bank operand at file `$000B04` from `$02` to `$82` redirects the common post-yield dispatcher continuation without rewriting saved object context.

The resume path at `$02:82B4–82BC` reconstructs a native RTI frame from the saved object bytes. Thus a saved bank remains a control address and is restored naturally. A changed saved bank such as object-record DP+$05=`$82` is an expected possible alias representation; it is not automatically a gameplay-state mismatch. Normalize only identified, valid saved control frames, never arbitrary bytes with bit 7 set.

The dispatcher also uses near indirect callback tables at `$85F4/$86F4` and near jump tables at `$82DC/$83DC/$8468/$8568`. Their high-bank mirrors contain the same addresses. Explicit long object-handler targets remain low under this limited proposal. Existing long cleanup exits can also drop dispatch back to the low mirror; complete coverage of such exits was not established here.

All nine raw PHK occurrences in bank `$02` were operand/table bytes, not PHK instructions. Nevertheless, the dynamic handler and coroutine graph is broader than the three rendering kernels and needs its own finite equivalence evidence.

## 6. Recommended next helper: collision / terrain lookup

Code range: `$01:A3ED–A6AA`, exclusive end `$01:A6AB` (the scheduler begins there). Important long-entry variants include `$A4E2`, `$A4E8`, `$A508`, `$A50E`, `$A52B`, `$A555`, `$A559`, `$A593`, and `$A5AF`.

Directly read profile evidence from `original_v3rush600.profile.tsv`:

- 17,501,502 attributed CPU master clocks and 611,429 instructions in the cluster.
- `$A42A` executed 5,524 times.
- `$A5AF` entered 1,634 times; `$A4E8` 1,204 times; `$A508` and `$A50E` 455 times each.

These are observed profile totals, not an isolated benchmark or a predicted speedup.

Why the scope is stronger:

- Internal code-flow targets remain inside this cluster.
- No explicit hardware-MMIO access, hardware multiply/divide access, PHK, PHB/PLB, long code call, scheduler entry, or bank-changing transfer occurs in it.
- Dynamic data reads, scratch writes, and long WRAM references remain unchanged when only the code entry bank changes.
- Balanced PHA/PLA, PHX/PLX, and PHP/PLP protect local data/flags; they do not consume or reinterpret the long caller's bank.
- The single indirect code call, `$A5DB`, indexes the four-word table at `$A5E4` with near targets `$A5EF`, `$A5EF`, `$A5EC`, `$A5F0`.
- On the valid title M8/X8 entry to `$A5AF`, low `$0018` starts at zero and receives two bounded increments separated by shifts. The internal helper returns used here leave X8. Final X is exactly 0, 2, 4, or 6, so the indirect-call table remains bounded. High scratch bytes do not enlarge the 8-bit index.

For an initially finite candidate, these 15 actual JSL instruction sites were verified against the original run profile. Change only each listed bank operand from `$01` to `$81`:

| Caller CPU | Target | File bank-byte offset |
|---|---|---|
| `$0193CA` | `$01A5AF` | `$0093CD` |
| `$01D8F7` | `$01A50E` | `$00D8FA` |
| `$01D8FF` | `$01A508` | `$00D902` |
| `$01D91E` | `$01A4E8` | `$00D921` |
| `$01D938` | `$01A4E8` | `$00D93B` |
| `$01D950` | `$01A4E8` | `$00D953` |
| `$01D95F` | `$01A5AF` | `$00D962` |
| `$01D973` | `$01A50E` | `$00D976` |
| `$01D978` | `$01A508` | `$00D97B` |
| `$01D9A1` | `$01A559` | `$00D9A4` |
| `$01D9B5` | `$01A50E` | `$00D9B8` |
| `$01D9BA` | `$01A508` | `$00D9BD` |
| `$01E26F` | `$01A52B` | `$00E272` |
| `$028F0F` | `$01A4E8` | `$010F12` |
| `$028FCD` | `$01A5AF` | `$010FD0` |

Other unpatched callers remain valid and slower. Further raw call signatures were found, but raw matches were not included in this verified observed-call list. Preserving instruction boundaries matters more than blanket coverage.

## 7. Current v4 arithmetic-MMIO wait audit

The final additional audit was explicitly bounded to the existing v4 patch scope. Its manifest was read, not edited. Candidate identity recorded there: `0578e768cde69530e3c4d53f8cd0a75209461c5b3d99b33db6e4b9c9dfdff5fa`. No new candidate or broader handler transformation is proposed by this section.

A complete literal-address-pair census in original code banks `$01/$02` found arithmetic-MMIO references only in bank `$01`. Contiguous instruction context establishes the following five trigger/wait/read sequences:

| Operation | Trigger instruction CPU | Unmodified wait CPU range, inclusive | First result-read CPU | Wait alone at fastest ROM fetch |
|---|---|---|---|---|
| Division | `$018974` | `$018977–897E`: eight NOPs | `$01897F` | 16 CPU cycles, at least 96 master clocks |
| Division | `$0189B0` | `$0189B3–89BA`: eight NOPs | `$0189BB` | 16 CPU cycles, at least 96 master clocks |
| Multiplication | `$018A73` | `$018A76–8A79`: four NOPs | `$018A7A` | 8 CPU cycles, at least 48 master clocks |
| Division | `$018A81` | `$018A84–8A8B`: eight NOPs | `$018A8C` | 16 CPU cycles, at least 96 master clocks |
| Division | `$019715` | `$019718–971F`: eight NOPs | `$019720` | 16 CPU cycles, at least 96 master clocks |

The original divisor/multiplier-result read instructions add further opcode/operand fetch time after these waits. The later product-high read at `$018A99` follows the shared multiply routine at `$018A73`, so it also inherits the four-NOP wait. Dividend/multiplicand setup writes were identified separately and are not mistaken for triggers.

The local bsnes implementation starts an eight-cycle multiplication or sixteen-cycle division when its accurate math path is enabled. NOP performs its opcode fetch plus one idle cycle. FastROM changes the duration of an eligible ROM bus cycle; it does not delete a NOP or its idle cycle. The retained sequences therefore preserve the requisite cycle counts even when reached in bank `$81`. No v4 patch replaces, shortens, or branches around these waits.

The three rendering kernels, bounded dispatcher control code, and collision helper cluster contain no explicit arithmetic-MMIO access. The task-zero experiment may make same-bank near callees faster, but the identified math helpers retain the waits above. This census did not establish an all-game proof that an arbitrary indirect data pointer can never address MMIO. Such a pointer would require separate valid-state/address evidence.

Conclusion: no arithmetic-unit insufficient-wait hazard was identified in the current patch scope. This is a static timing assessment, not a new emulator or hardware experiment. Keep emulator fast-math shortcuts disabled in any test intended to validate real wait behavior.

## 8. Verification and claim limits

- Compare original versus candidate from cold boot and from equivalent actual gameplay states. A pre-existing low-bank suspended task will not become high simply because a fresh-task trampoline changed.
- Compare complete rendering and audio streams, DMA source/payload behavior, game-update counts, object state, and full OAM. Separate audio callback chunk boundaries from persistent sample-stream differences.
- Attribute speedups to useful work; exclude scheduler wait-loop acceleration from slowdown claims.
- Distinguish game-data differences from validated CPU/task/object saved-control-bank aliases, and record any normalization exactly.
- Preserve original NMI publication ordering and audio/PPU/HDMA ownership. Faster useful work can legitimately change which VBlank observes a complete update; this is not identical absolute-time execution.
- Do not globally accelerate unknown routines adjacent to arithmetic MMIO without checking their minimum write-to-read delay. The recommended collision cluster avoids this internal hazard; that finding is not a proof for arbitrary helper routines.
- No runtime equivalence experiment was run by this audit worker. Runtime successes reported separately by the implementing parent remain separate evidence.


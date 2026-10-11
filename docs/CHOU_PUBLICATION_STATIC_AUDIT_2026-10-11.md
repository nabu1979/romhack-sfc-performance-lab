# 超魔界村 $0379 publication-order addendum

2026-10-11 UTC. Read-only original-ROM inspection. No ROM edits, repository edits, emulator runs, or new performance experiments. Source SHA-256 is 514cfb608ef9107739795623973f18ff3aea48eb6c7509e63f957edd10e52378. This supplements [the earlier boundary audit](../results/2026-10-11/sa1-generalization/audits/CHOU_BOUNDARIES.md). This is the pre-implementation static record; see [the later execution report](SA1_DYNAMIC_AND_PUBLICATION_CONTRACTS_2026-10-11.md) for measured results.

## Result

The smallest new title-specific integration candidate is still the 40-byte init routine at $018593. Keep its first visible 16-bit zero write to $0379/$037A on the S-CPU at the original call boundary, run the original kernel on SA-1 into its private I-RAM/BW-RAM output domains, copy back only the other 42 bytes, and return to the exact original caller continuation. Let the original title code perform publication later.

Do not implement a new universal publish=1 at the end of the init wrapper. $0379 gates multiple NMI consumers, not merely OAM. It is a persistent nonzero gate, not a completion acknowledgement. Two original caller paths even publish $0379 and $037A in different orders. The common runtime should own its own mailbox completion protocol; these title flags remain S-CPU-owned.

This is a proposed minimal protocol whose order follows the inspected original code. It is not yet a proven interrupt-safe hook for arbitrary game states or identical absolute timing.

## 1. $0379 access census

A complete byte-pattern search of the normalized 1 MiB source found these eight plausible executable absolute-$0379 operand sites, all supported by contiguous surrounding code:

- $00821F: LDA $0379, M8, sole found explicit direct read. NMI branches at $008222.
- $018595: STZ $0379, M16 after REP #$20. Clears BOTH $0379 and $037A.
- $01803D: INC $0379, M8 in the short $018021 update path.
- $01AC6D: INC $0379, M8 in transition/setup code following state reload and display-state preparation.
- $01AE47: INC $0379, M8 in a setup/fade iteration that invokes $04F003/$01F6E9/$01B2D6, then yields through $01A728.
- $01B223: INC $0379, M8 in the broad main-work path after OAM construction and remaining tail.
- $048C69: INC $0379, M8 after $018074 explicitly clears the OAM buffer; transition code.
- $04938D: INC $0379, M8 in transition code before NMI-control call $01833A.

Thus there are six explicit INC sites, one explicit STZ site, and one explicit LDA site. The non-main INC sites are important: $0379 does not universally mean completion of the $01B1A0 probe window.

Other known writes cover the address without naming it:

- Reset at $008160 clears $7E:0000–1FD7 via STZ $0000,X while DBR=$7E. This includes both flags.
- $0180BE clears low WRAM $031E–1FB1 via STZ $031E,X, under its normal DBR0/M8 caller conditions. Called from scene initialization, including $01ACD9 and $048C46.
- $018673 STA $0378 and $018685 DEC $0378 are M8 in the closed OAM-builder CFG. They do not touch $0379 on that validated width path. A hypothetical M16 entry would be a different unsupported contract.

Coverage limit: this is an exhaustive search for literal $0379 operands plus identified covering clear loops, not a proof that every arbitrary indirect/indexed/DP/DMA destination in the complete game can never alias the flags. False-positive $0379 byte pairs in apparent data were not promoted to executable accesses. Dynamic address/event observation is needed to close that broader claim.

## 2. NMI acceptance condition and what it gates

NMI at $0081F7 saves full CPU context, sets D=0 and DBR=0, switches M8/X8, increments $02C4, disables HDMA at $420C, and temporarily adjusts interrupt control through $018343. At $00821F it loads the single BYTE $0379:

- If zero: branch directly to $00825B.
- If nonzero: reset OAM address through $2102/$2103; program DMA channel 0 with mode 0, PPU destination $2104, source $7E:F100, count $0220; trigger at $00824F.
- Then call $008669 (queued VRAM transfers), $00893C (another requested VRAM transfer), and $0085AA (three sets of tile/VRAM updates).
- Rejoin at $00825B, where numerous other PPU/APU/DMA tasks still run regardless of $0379.

The exact OAM consumption range is $7E:F100–F31F, 544 bytes. It is not the old probe's 256-byte projection.

The handler does not clear $0379 at acceptance. A nonzero value continues to permit these consumers on later NMIs until foreground initialization/reset clears it. Do not interpret it as a worker request/ack counter and do not substitute STA #1 for arbitrary original INC sites.

$008669 separately tests $037A != 0 and $037B != 0. If both are set, it consumes the $037C-based eight-byte DMA descriptors, then at $0086AD/$0086B0 clears $037A and $037B as bytes. It is only reached through the nonzero-$0379 gate. No $0379 clear occurs there.

## 3. Original order differs between callers

### Broad main-work path

1. $01B1B8–B1BD constructs A=0 and sets D=0.
2. $01B1BE calls init $018593. Its first data write at $018595 clears $0379/$037A; later init stores reset the OAM counters, packed-bit scratch, high-table bytes, and sprite budget.
3. Return $01B1C2; ordinary CPU game work runs, including $02821B and other title-specific calls.
4. $01B20F calls culling/list construction $0184C3.
5. $01B213 calls OAM construction $0185BB; returns to $01B217.
6. CPU tail calls at $01B217 ($01B9A8), $01B21A ($01B4EF), $01B21D ($01BDB8) must remain in order.
7. $01B220 calls $01B2D6: if $037B != 0, INC $037A at $01B2DB.
8. $01B223 INC $0379 publishes the gated work.
9. $01B226 executes another CPU tail; $01B22C yields through the scheduler. $01B230 waits/re-yields while $037A remains nonzero.

### Short $018021 path

1. Yield first via $018023 → $01A728; then clear two unrelated state bytes.
2. $01802D calls the same init; return $018031.
3. $018031 calls $02821B; $018035 calls culling; $018039 calls OAM construction.
4. $01803D INC $0379 publishes FIRST.
5. $018040 tests $037B and, if nonzero, $018045 INC $037A occurs SECOND.
6. RTL at $018048.

The short path permits an NMI after $0379 publication but before $037A publication to consume new OAM while deferring that VRAM queue. Moving both flags into a single common final publish changes this observable ordering. Returning to each original continuation preserves the difference.

## 4. Minimal S-CPU/SA-1 split for init

Preconditions remain E0, X8, D0, DBR0 with nonoverlapping SA-1 code/stack/mailbox/data domains and verified exact source identity.

A. At the original init entry, retain the S-CPU REP #$20 and STZ $0379 as the first state-changing title operations. Keep the single 16-bit STZ semantics, including $037A; do not replace it with two independently interruptible byte-store instructions or move it after expensive setup.

B. The common worker computes the original 40-byte kernel, with only the long-store bank redirection already identified. Its local zeros for $0379/$037A remain available to the kernel oracle but are not copied back to title WRAM by the live bridge. No game data inputs are needed, so asynchronous RAM-version merging is unnecessary for this kernel.

C. Copy back 42 bytes only:

- $0042–0045, four bytes
- $0344–0345, two bytes
- $0374–0377, four bytes
- $7E:F300–F31F, 32 bytes

Exclude $0379/$037A from live result publication. Preserve $0378 and all other sentinel/neighbor state. Return the verified original A/X/Y/D/DBR/P/S/PC semantics, not the bridge's temporary flags.

D. Return to $01B1C2 or $018031 according to the actual JSL caller. Continue original game work, culling, OAM construction, and CPU tail. Existing INC $0379 performs publication at the title's original location. Do not publish from the init wrapper.

The resulting order is:
S-CPU early invalidate → SA-1 init compute → 42-byte copyback → original foreground work/OAM construction/tail → original per-path flag publication.

This leaves the full OAM builder on the S-CPU and is intentionally only a small reusable-integration demonstration. Its cost is likely dominated by dispatch/copy overhead; no performance benefit follows from this proposed split.

## 5. Interrupt and transfer safeguards

- The observed calls are foreground, unlike Gradius's NMI-owned OAM call. NMI may interrupt any bridge setup/wait/copy code.
- Prefer direct S-CPU loads/stores for these 42 bytes. Reusing DMA0 from a generic Gradius bridge requires additional synchronization because this title's NMI also programs DMA0. Saving/restoring seven registers alone does not prevent NMI from overwriting a partially configured transfer. Avoid WRAM data-port $2180/address-register state as well for this tiny copy.
- Preserve I and interrupt-control state. IRQ at $0083A4 acknowledges $4211, waits on $4212, restores HDMA via $420C, and writes $4200. A blanket SEI or disabling $4200 to protect the whole worker interval changes original scheduling and is not justified by the init contract.
- $0379=0 protects the identified gated consumers. It does not suppress all NMI DMA or HDMA. Unconditional NMI paths include descriptor-driven transfers at $008A56 onward and other DMA work. No all-state proof of their source-range disjointness from these output bytes was established here.
- Therefore validate, in each supported observed state, that external CPU/DMA/HDMA events do not read or write the delayed 42-byte outputs before copyback, and that there are no output-domain overlaps with shared runtime state. Any such overlap is a reject/unknown condition, not silently handled by the flag.
- Waiting longer can change which VBlank observes the gate, even when order is correct. Distinguish partial-order/snapshot equivalence from identical master-cycle timing or identical frame delivery.
- On a failed/unfinished worker request, do not publish readiness. Do not reuse the game's $0379 as the runtime timeout/completion flag.

## 6. A later OAM-only offload uses the same ownership rule

If the larger $0185BB kernel is later proven and relocated, keep the original S-CPU init/early invalidate and game-work sequence. At $01B213 or $018039, capture its actual inputs, execute the worker, and copy all validated outputs back before returning to $01B217 or $01803D. Do not hoist $0379 publication ahead of the remaining tail. This needs the outstanding DP/logical-pointer/DBR adapters and full dynamic I/O closure; the closed 544-byte CFG alone is insufficient.

Moving the entire old $01B1A0–B229 marker window to SA-1 is not this minimal candidate. It contains many title-specific calls and scheduler/peripheral dependencies.

## 7. Finite verification before claiming the hook

Use saved actual pre-call states, record their exact identities, and compare ordinary source execution against the bridge with observer-on/off controls. Include at least these NMI placement classes when the harness supports them:

- before the early STZ: any accepted DMA must consume the previous complete published output;
- after early STZ and before/during SA-1 completion: $0379 must remain zero, gated consumers must be skipped;
- during the 42-byte copyback: the same gate must remain zero, and external accesses to delayed bytes must be absent or explicitly supported;
- after copyback but before the original publication: no early acceptance;
- after original publication: the complete 544-byte OAM payload and gated VRAM descriptors are consumed;
- on the short caller specifically, between INC $0379 and conditional INC $037A: preserve the original permitted distinction.

Compare PPU DMA byte payloads and source versions, not only final OAM/hash. Preserve the original caller ABI and full unaffected RAM. Add negative controls for late invalidation, premature ready publication, flag copyback, missing $037A clear, omitted I-RAM output copy, and DMA0 register interference if a DMA bridge is attempted.

The actual kernel captures reported by the writer are useful inputs, but no new event/interrupt validation was run in this read-only audit. All proposed integration claims remain pending those tests.

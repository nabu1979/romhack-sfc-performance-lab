# Gradius III SA-1 stage-transition test

Candidate result: passed. Baseline result: failed.
Candidate stage2 advancing updates: 863 / required 600.
Baseline stage2 advancing updates: 2; longest active-world stall: 258 frames.

Full transition access checks: 6737 contexts, 0 unexpected accesses, 4186 contexts, 0 unexpected accesses.

Pre-defeat candidate and baseline saved-state/BW-RAM equality: {'state': True, 'bwram': True}.

## Assistance and control

During designated traversal segments the frontend sets only player death-inhibition wordD4/D5 to0001 while main4/substate6 is active. Original routine00:D808 reads D4 and returns without setting death state when nonzero. No boss HP, stage, or CE-clear fields are modified. The ROM itself is not altered by assistance.

The old build completes the same observed16-to0 boss-hit sequence and then freezes under the same D4 assistance. Thus the assistance does not hide the reported transition defect in the control run.

## Coverage and limits

Input, executable and ROM hashes plus saved-state ancestry are checked. Fast-guarded segments retain lifecycle/publication/migration/mixed/escape checks but do not claim effective-address audit coverage. Full-audit segments are labeled separately.

Finite stage1 boss defeat, transition, and at least600 advancing stage2 updates; not whole-game or real-hardware certification.

Candidate ROM SHA256: 72a72f8bae939941e367ab6b291055dfb5f9eeb49e233adc96c0177edca8ee35
Baseline ROM SHA256: c5e5f18fec629aad51e93cd5f21af62db8c20dc17e9bbcb23e50b709eb2b38ad

This report is a local review artifact. It does not publish or deliver a build.

## Baseline cold-boot ancestry

All 11 fix2 saved-state links and ROM/controller-input hashes are verified back to cold boot. The original boot/menu probe is preserved under its exact historical hash. Three intermediate historical probe binaries are no longer available, and the first five segments predate per-frame boss telemetry. Those early segments establish recorded state ancestry, not a fresh complete behavioral replay. The strict final two-segment boss verification and byte-identical pre-boss state/BW-RAM control remain unchanged.

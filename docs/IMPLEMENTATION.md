# Bottleneck evidence, first research iteration

This branch is based on Yamabuki `be4edb712f5c7c0f9c9a8688085f1dd39f6f4843` and remains GPL-3.0-only. The scope is measurement, not SA-1 conversion. No commercial ROMs are supplied or fetched.

## What this iteration measures

`--bottleneck-report` emits a JSON evidence record for the captured interval. It retains `unknown` for SA-1 potential because neither input polling nor an inferred wait proves the game's logic deadline or the cost of a proposed SA-1 offload.

The physical accounting is:

- CPU master cycles: exclusive of GDMA and HDMA; includes running, WAI and STP time
- Halt master cycles: a subset of CPU time, observed when the CPU is not running
- Stopped master cycles: the STP subset of halt time, not spare CPU headroom
- GDMA master cycles: the emulator's fixed transfer/setup cost, removed from the triggering CPU instruction
- HDMA master cycles: observed bus-clock advance during line setup/table/data transfers
- Elapsed master cycles: independently read from the bus clock between observed VBlank boundaries

CPU + GDMA + HDMA must equal independently observed elapsed cycles. Halt/STP must not be added to that sum. A discrepancy is reported; it is not normalized away. These measurements describe Yamabuki's timing implementation and have not yet established hardware accuracy.

The first interval from power-on or a restored state may be partial. Each sample carries the observed clock boundaries and an explicit partial flag. Instruction execution and GDMA are atomic in this core, so observed boundaries can overshoot the ideal raster deadline. We do not redistribute those cycles across invented sub-instruction timestamps.

The older `work` and `idle` fields remain heuristic annotations. A loop's classification can settle after a frame boundary, so their per-frame sum is not an independent physical budget. Fixed-address arithmetic can resemble a spin. Polling a hardware device is not automatically free headroom. No claim that utilization is a guaranteed upper bound is made by the new evidence mode.

## Warm-up and replay

Warm-up is excluded by beginning a measurement epoch at the VBlank boundary after the last skipped interval. The emulated machine is not reset. Live routine identities and interrupt context survive, while boot heat, footprints and staged loop cycles are cleared. A live call spanning the boundary is not counted as a new call; its inclusive time is only the measured suffix. Coverage collection can still intentionally cover boot and is a separate observation window.

A movie's identity/region/accuracy checks are distinct from synchronization verification. The first evidence iteration records synchronization limitations explicitly; it cannot certify that every supplied movie replayed correctly merely because its ROM CRC matches. Per-poll movie budgets are upper bounds, not durations of verified gameplay. Keep explicit frame limits small and inspect capture-completion metadata.

Mid-frame initial states, per-lap movies, and a runFrame with zero or multiple VBlank closures are refused. The profile path uses the fast core. Unsupported accuracy/region combinations must be rejected rather than silently misrepresented. CPU-overclock experiments are outside this iteration: the existing implementation also affects HDMA accessor time, so it is not a clean CPU-only counterfactual.

## Interpretation rules

- An input-poll gap means no controller register read was observed in the interval. It does not independently establish a missed game-logic update.
- Short/long gap grouping is a sequence statistic. The legacy 12-frame and 2% thresholds are not validated causal thresholds.
- PPU output limits, CPU compute, DMA occupancy, APU waits and deliberate pacing need separate evidence. A PPU runs alongside the CPU; its time is not another summand in the CPU bus budget.
- High SA-1 potential requires validated gameplay deadline misses, evidence of CPU compute on the relevant critical path, and a plausible offload with transfer/synchronization/contention costs accounted for.
- Low potential requires positive evidence that the target issue would not improve under the proposed CPU/offload change, scoped to the captured scene and proposal.
- Otherwise the correct result is unknown. Existing chips, incomplete capture, unsynchronized input, uncertain waits or unsupported timing can all force unknown.

## Focused verification inventory

The source contains new bounded synthetic checks for:

1. The 256th short lag run, the full 768-run capacity, and explicit truncation
2. CPU/GDMA/HDMA conservation against an independent clock interval, including a deliberately mismatched/reversed interval
3. A fixed-footprint loop whose heuristic idle label cannot hide physical CPU execution
4. Warm-up epoch clearing with nested main/interrupt call context preserved
5. A tiny generated ROM performing GDMA and HDMA, then STP; measured and uninstrumented machine state/framebuffer/save bytes must agree
6. VBlank-aligned epoch reset and exclusion of boot-only MMIO observations
7. Independent input-register counts, preventing consumed movie-feed latches from duplicating an interval
8. Detection and rejection of zero/multiple VBlank boundaries caused by unsupported dynamic overscan changes
9. Frontend evidence arguments/conflicts and cautious report semantics

Test status belongs in the run log. The existence of these tests is not a claim that they have run or passed. The initial source audit was static only; compiler installation and test execution are separate authorized steps.

The smallest test command is direct `zig test src/core/profile.zig -O Debug`, which uses only the Zig standard library and synthetic data. Use the pinned Zig 0.16.0, one allowed CPU, a short timeout and workspace-local caches. Do not run `tools/fetch_test_data.sh`, full ROM libraries, shader builds or conversion campaigns for this first gate.

## Deliberately deferred

- Hardware-calibrated HDMA timing or full event-level raster accounting
- Complete memory/MMIO access traces and mapper-exact SA-1 relocation proof
- Game-specific main-loop completion/deadline hooks
- End-to-end sync certification for every movie type
- CPU-only clock perturbation with invariant non-CPU timings
- PPU overflow/VRAM/OAM/CGRAM per-frame evidence export
- Transfer, mailbox, synchronization and bus-contention models for SA-1
- Held-out gameplay corpus, independent emulator comparison and real-hardware validation

This is a reusable observation layer and regression fix set. It is not an SA-1 speedup estimator, a proof that a game needs conversion, or a modified game ROM.

## Legacy-report compatibility limit

The older `--sa1-report`/conversion-facing hot-set interpretations remain heuristic. Their cumulative routine/census state can include the final `runFrame` post-VBlank tail, beyond the last collected sample. They must not be substituted for the new evidence mode's per-interval physical totals or treated as a validated SA-1 recommendation. This checkpoint neither executes nor validates conversion generation.

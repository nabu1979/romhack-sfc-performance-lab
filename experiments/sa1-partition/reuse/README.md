# Two-invocation SA-1 worker reuse control

## Result

One powered SA-1 worker accepted request sequence 1 then 2, without an intervening reset, and computed the two original sampled Gradius III wide-plus-OAM jobs. Each call received its full observed sparse input and returned the exact consumer-visible output subset.

| Invocation | Sparse input bytes | Consumer bytes returned | CPU interface master cycles | SA-1 compute master cycles including interpartition JSL |
| --- | ---: | ---: | ---: | ---: |
| Sampled job 1 | 1,506 | 633 | 298,452 | 206,948 |
| Sampled job 2 | 1,706 | 634 | 275,584 | 172,348 |

These are row-specific protocol measurements. No larger performance claim is made.

## What was tested

- Both jobs ran on the same powered worker, through the same CPU function entry and the same relocated game entrypoints.
- The worker loop waited for `request != done`, saved the accepted sequence, computed both partitions, published output registers and the done sequence, signaled completion, and returned to waiting. The CPU cleared the preceding completion signal before each request.
- The CPU function saved its dynamic input A/X/Y/P into shared mail, copied the full sparse input, submitted the request, waited, copied the consumer output, restored the result registers, and executed RTL. Neither job's compute result was supplied by the host.
- At both CPU returns: exact sampled output A/X/Y/P, D=$0000, DB=$01, S=$1fff, and native mode. At both SA-1 entries/returns: D=$6000, DB=$01, native mode, and the documented private stack contract.
- Each original instruction path matched exactly after removing only the known interpartition JSL and the multiply adapter. The adapter matched its exact 16-instruction sequence ten times per job.
- Full WRAM, IRAM, and BW-RAM were checked after each invocation. All nonstack bytes matched their explicit expected values, including retained bytes from the preceding invocation. Only CPU WRAM $1ffc-$1fff and SA-1 IRAM $01d5-$01ef were excluded as private stack slots.
- DMA channel 0 registers $4300-$4306 were restored on both calls, using distinct initial values for the second call.
- Passive per-job memory snapshots ran in observer-on and observer-off modes alike. On/off/on produced bit-identical full memory snapshots after both jobs and identical final serialized core states. The two observer-on measurements also matched exactly.

## Boundaries

This is **two sampled jobs with reseeded inputs**, not natural game continuation. Before call 2, CPU fixture code writes all 1,706 input bytes from private literals, outside the measured interface. Other bytes retain the preceding call's state. This does not demonstrate an eight-byte refresh, resident-state reconciliation, or scheduling/pacing changes.

Measured CPU intervals begin at the function's first instruction and end at its caller return PC: the function RTL is included; the outer JSL, cold-ready wait, and second input reseed are excluded. SA-1 intervals cover the actual wide and OAM paths plus their interpartition JSL.

The two original sampled entry A/X/Y/P sets happen to be identical. Both calls use the dynamic mailbox ABI, but this is not distinct-entry-register-value coverage.

The WRAM port is explicitly exclusive scratch: its address is not restored. The original sampled $6f window has no $2180 access. DMA external registers $4300-$4306 are tested; no claim is made about general DMA internal state preservation. Game PPU, NMI, interrupt reentrancy, concurrent access, frame pacing, and whole-game operation remain outside this fixture.

## Evidence and execution

Aggregate evidence: `evidence/two-jobs-reuse-controls.json`.

Own source: `make_reuse_fixture.py`, `check_reuse.py`, `build_reuse.py`, and `source/reuse-harness.cpp`.

The frontend was compiled against the already built pinned official bsnes core objects. Every frontend compile, link, and emulator process used the existing `run_bounded.py`: one CPU core, nice 10, at most 90 seconds wall time and 2 GiB address space, no GUI or runtime network. The first frontend compile failed due to an `array` helper-name collision with nall; renaming the helper fixed it. No stale executable was run after that failed compile. There were no emulator failures or cap hits.

Generated ROMs, input literals, RAM dumps, private instruction paths, serialized states, object files, and executables stay private and are not deliverables. Only the aggregate evidence and self-authored source should be shared.

To re-check the existing private artifacts without another emulator run:

```
SFC_RUN_TAG=controls python reuse/check_reuse.py repeat verify-existing
```

To run a new bounded A/off/A experiment, use a new tag; existing process evidence cannot be overwritten:

```
SFC_RUN_TAG=new-tag python reuse/check_reuse.py repeat
```

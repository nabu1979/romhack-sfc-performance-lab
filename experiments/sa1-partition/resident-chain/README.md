# Two-job resident BW-RAM dataflow gate

## Result

The finite resident-state dataflow test passed. One powered SA-1 worker executes both original sampled Gradius III wide-plus-OAM jobs, using request sequences 1 and 2. After job 1, only the eight observed outside-written bytes are updated in CPU WRAM and copied into BW-RAM. There is no worker reset, second full-input reseed, or state restoration between jobs.

The original second job's 1,706 logical input bytes match at its actual SA-1 entry: 454 bytes retained from job 1, 1,244 cold/earlier bytes, and 8 freshly merged bytes. Of the 454 retained inputs, 318 were never returned to CPU WRAM after job 1. All 458 unexported first-job written bytes remain in the explicit BW-RAM state model, including those not read by job 2.

| Invocation | Logical input | Runtime CPU-to-BW input | Consumer return | Measured CPU interface master cycles | SA-1 compute master cycles | Original selected CPU master cycles |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Job 1 | 1,506 | 1,506 | 633 | 298,452 | 206,948 | 625,326 |
| Job 2 | 1,706 | 8 | 634 | 182,958 | 172,348 | 510,866 |

Both rows use their own measured interface and source timing. SA-1 compute includes the interpartition JSL. This is an isolated dataflow measurement, not frame-speed evidence.

## Cold setup is real and separately charged

The cold initial dictionary is the union of:

1. Job 1's 1,506 first inputs.
2. Job 2 inputs that are neither job 1 candidate writes nor the eight fresh outside bytes.

There are 1,890 unique initial bytes: 384 beyond the first job's inputs. All 860 overlapping initial values agree. No later candidate-derived value is substituted into this dictionary.

The fixture host initially seeds these 1,890 bytes in CPU WRAM. That host materialization has no emulated cycle cost. Before either measured job, actual CPU instructions copy the full 1,890-byte dictionary into real BW-RAM, then restore the initial DMA0 register seed. This CPU setup costs 103,172 master cycles. It is excluded from both job interfaces, reported separately, and not amortized away. The first job conservatively recopies its original 1,506-byte input shape inside its interface.

Between jobs, fixture CPU instructions write only $0020–$0021, $0028–$0029, and $004e–$0051 from the second original sample's private values. Those eight outside writes and the fixture's distinct DMA0 test seed occur before the measured second call. The second call copies only those three small ranges into BW-RAM.

## What passed

- Exact sampled logical inputs at both actual SA-1 entries.
- Exact full BW-RAM model at cold initialization, both entries, and both returns. All 131,072 BW-RAM bytes are checked with no excluded BW locations.
- Exact full CPU WRAM at both entries and returns after accounting for cold initialization, fixture code, private stack, 633/634 visible output bytes, and the eight outside-written bytes. No other game-data update is excused.
- Exact IRAM state at both returns except the documented SA-1 private stack slots.
- Original instruction path per job, removing only the known interpartition JSL and multiply adapter. The exact 16-instruction multiply adapter sequence runs ten times per job.
- Exact input/output A/X/Y/P, D/DB, stack, and native-mode contracts at each CPU and SA-1 boundary.
- DMA channel 0 registers $4300–$4306 restored on both calls with distinct per-call test seeds.
- Observer-on/off/on identity of both complete post-job memory snapshots and final serialized core state. On/on timing, entry snapshots, and cold-copy timing are identical. Extra cold/entry snapshots are observer-on only, passive, and do not alter emulated clocks.

CPU WRAM exclusions are $1ffc–$1fff; SA-1 IRAM exclusions are $01d5–$01ef. The two original sampled input register sets happen to be identical, so this is not different-value input-register coverage.

## Exact relocated code span passes sampled ownership

The existing six-frame original-game observation covers 71,823 instructions, 80,721 CPU data events, and 17 DMA transfers totaling 5,364 source-byte accesses. CPU data accesses and a conservative four-byte instruction-fetch range per instruction do not touch CPU WRAM $7f0000–$7fffff. CPU/DMA accesses do not touch $7e1ffc–$7e1fff. There are no observed CPU or DMA WRAM-port $2180 accesses, and no observed HDMA enable.

Real DMA reads these ranges elsewhere in the bank:

- $7f2100–$7f217f
- $7f2300–$7f237f
- $7f3500–$7f36ff
- $7f7200–$7f761f

That is 1,824 distinct bytes and 2,080 accesses including repeated transfers. An initial isolated run installed padded code across the entire 64 KiB bank and therefore conflicted with these reads. Its 15,928 occupied code bytes at $7f0000–$7f3e37 also overlapped 768 distinct DMA-source bytes, so the initial failure was not solely padding. Historical aggregate `evidence/two-jobs-resident-controls.json` preserves this failed ownership result.

The final fixture relocates those 15,928 authored code bytes to $7f8000–$7fbe37 and installs only their actual length. It does not copy ROM padding into the rest of CPU WRAM. The full-memory checks ensure the remainder stays at its fixture baseline except explicitly accounted game-data or private-stack writes.

The exact new code span and $7e1ffc–$7e1fff private stack have zero overlap with observed CPU data, conservative instruction fetches, or DMA source bytes. The final A/off/A execution repeats every dataflow and observer control successfully, with the same measured cycle counts. This closes ownership only for the existing six-frame observation, not for universal game lifetimes.

## Boundaries

Measured interfaces start at the CPU function's first instruction and end at its caller-return PC. Function RTL is included; outer JSL, cold-ready wait, cold initialization, and outside fresh writes are excluded. WRAM port address is exclusive fixture scratch and is not restored. DMA external registers are checked; no general DMA internal-state preservation claim is made.

No natural game CPU/PPU/NMI continuation, interrupt reentrancy, concurrent access, pacing, frame timing, or whole-game operation is demonstrated. The exact final code span passes the sampled ownership check; a whole-bank reservation would still fail.

## Artifacts and reproducibility

Shareable final aggregate: `evidence/two-jobs-resident-relocated.json`. The earlier `evidence/two-jobs-resident-controls.json` is historical, with successful dataflow but failed code ownership.

Shareable self-authored source: `make_resident_fixture.py`, `check_resident.py`, `build_resident.py`, and `source/resident-harness.cpp`.

All generated ROMs, input literals, RAM dumps, instruction paths, raw logs, serialized core states, object files, and executable files stay private. Do not package `private/`, `resources/`, driver logs, or compiled files.

The frontend reuses the existing pinned official bsnes core objects. Frontend compilation, linking, and all three emulator processes use the existing `run_bounded.py`: one CPU core, nice 10, at most 90 seconds wall time, 2 GiB address space, no GUI or runtime network. All five final-layout processes completed successfully with no cap hits. The five earlier-layout processes also completed; their ownership failure was found by the static access audit and fixed by the one relocation, not by an expansive layout search.

Reverify the finished evidence without another emulator run:

```
SFC_RUN_TAG=relocated python resident-chain/check_resident.py repeat verify-existing
```

A new emulator run would require a new record tag. The runner refuses to overwrite existing execution evidence. The finite requested A/off/A test is complete; no further runs are needed for this result.

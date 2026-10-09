# Private actual-partition replay

GPL-3.0-only. [Findings, cause classification and limitations](../../docs/SA1_PARTITION_2026-10-09.md). Source is independently authored; no existing Gradius III port code is used. Commercial ROM bytes and generated fixtures are not included.

## Workspace contract

These scripts preserve the exact tested relative workspace layout. Create a private parent directory with these sibling workspaces:

- `sfc-bsnes-20261009`: official pinned core, its unchanged built objects `build/0.o` through `build/32.o`, self-authored `research/make_fixture.py`, and bounded runner from [bsnes-sa1](../bsnes-sa1/README.md).
- `sfc-live-contract-20261009`: verified private Japanese ROM `private/gradius3-jp.sfc`, six-frame traces `private/6f-wide-A1.json` and `private/6f-oam-A1.json`, and `evidence/residency-analysis.json` from [sa1-resident](../sa1-resident/README.md).
- `sfc-sa1-kernel-20261009`: kernel-instrumented pinned `upstream/`, `source/coprocessor.o`, and an `address-audit/` directory. See [sa1-kernel](../sa1-kernel/README.md).
- `sfc-sa1-partition-20261009`: copy this experiment directory here, preserving its `source/`, `contracts/`, `reuse/` and `resident-chain/` structure. Create private `private/`, `evidence/`, `resources/` directories at each experiment root as needed.

The required ROM SHA-256 is `47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043`. No script downloads or supplies it. Private traces must match the [case manifest](../../results/2026-10-09/sa1-partition/contracts/case-manifest.json). The build requires already approved official bsnes commit `78474e5d39f58872dc21aca18cf9eb583b147fe7`. Preserve its GPL and copyright files. No full upstream copy is embedded here.

The names above are workspace names, not repository-root folders to create in the published source tree. Outputs containing game data belong only in the private workspace.

## Finite reproduction sequence

1. Copy `address-audit/analyze_address_modes.py` and `validate_address_audit.py` into the kernel workspace's `address-audit/`. Run the analyzer through `run_bounded.py`, explicitly providing `--source-root`, `--sa1-root` and `--out` if needed. Validate the emitted census. The published aggregate is a reproducibility reference, not a replacement for private input validation.
2. Run `contracts/extract_contracts.py`, then `contracts/verify_contracts.py` through the bounded runner. They emit four private isolated cases and two private combined cases plus non-value aggregate evidence.
3. Copy the kernel-instrumented `upstream/` to the partition workspace. Apply `source/passive-partition-hooks.patch` with `patch -p1`. It adds a static refresh counter and a read-only DMA-register accessor without serialized fields or emulated bus accesses.
4. Run `build.py UNIQUE_TAG`. Compilation and linking are individually bounded. Optional `harness` rebuilds only the frontend when the core patch is unchanged. It reuses the kernel coprocessor object and unchanged base objects.
5. With unique `SFC_RUN_TAG` values, run `check_partition.py job1-wide sa1 repeat`, and the corresponding `job1-oam`, `job2-wide`, `job2-oam` cases. `scpu` performs original S-CPU calibration. Each run uses the bounded runner. The saved refresh evidence independently counts the clock difference.
6. `check_combined.py 1 repeat consumers context` checks the first complete dynamic handoff. Omitting `consumers` returns all written bytes; omitting `context` runs the historical one-shot form. Those historical forms have narrower preservation claims.
7. `check_combined_negative.py` and `check_context_negative.py` must reject missing consumer output and incorrect DMA restore despite completion.
8. Build and run `reuse/` only if reproducing the separate worker-reuse control. For retained-state evidence, use `resident-chain/build_resident.py UNIQUE_TAG`, then a unique `SFC_RUN_TAG` with `resident-chain/check_resident.py repeat`. That test initializes the cold union, executes both jobs, merges only eight fresh bytes, and verifies sampled placement ownership.
9. `SFC_RUN_TAG=relocated python resident-chain/check_resident.py repeat verify-existing` rechecks the exact finished local artifacts without executing the emulator again. Other tags must match their own existing files. Do not overwrite the resource records.

Keep DelayedSync, FastMath, PPU Fast, DSP Fast and Hotfixes false; CPU and SA-1 clocks 100%; OpenMP off. Every bounded process uses one core, nice +10, at most 90 seconds and 2 GiB. Runtime has no GUI or network. Stop rather than expand these caps.

## Interpretation

`evidence/` files produced by checkers contain hashes, counts, timings and assertions. `private/` and raw resource `.log` files contain actual data and must not be published. Source file hashes in historical aggregates describe the exact measured local revisions; later source packaging does not retroactively change those hashes.

The final resident result uses only the occupied helper span at $7f8000–$7fbe37. The older full-bank fixture is retained solely as an explicitly failed ownership control. See [resident-chain details](resident-chain/README.md). The isolated one-shot frontend still installs its old padded fixture by design and must not be described as live-game-safe.

Both sampled entry register sets happen to be equal, so dynamic marshalling is measured but varied-value input-register coverage is not established. Full final memory guards do not prove absence of transient writes. Stack slots are explicitly excluded. WRAM-port address ownership, interrupt reentrancy and arbitrary DMA internal state remain bounded by the stated fixture contract.

## Retained tail and actual next NMI

The final [boundary test](boundary/README.md) extends the first job through its original tail, busy clear and real PPU-triggered NMI/DMA. Copy boundary source into the private partition workspace's `boundary/`. Its [source contract](boundary/contract/README.md) requires a `--frames 0 --dump-ram` export from the already verified private Yamabuki anchor; raw snapshots remain private. Extract and verify that contract before building/running the boundary fixture. Copy partition `upstream/` into `boundary/upstream/` and apply the incremental `source/passive-boundary-dma.patch` there. Runtime/build limits stay unchanged.

Published boundary aggregates and resource JSONs are under `results/2026-10-09/sa1-partition/boundary/`, while authored code is here. The published path map maps the original workspace allowlist to repository paths. README references such as `evidence/` and `resources/` describe the reproduction workspace, not a promise that private raw files are in the repository. The exact source allowlist itself is preserved as historical provenance.

### Exact anchor export prerequisite

From the common parent of the four private workspaces, run the existing approved Yamabuki build through the bounded runner:

```sh
python3 sfc-sa1-partition-20261009/run_bounded.py --record sfc-sa1-partition-20261009/boundary/resources/dump-anchor.json -- sfc-live-contract-20261009/yamabuki/.research-check/yamabuki-headless sfc-live-contract-20261009/private/gradius3-jp.sfc --state sfc-live-contract-20261009/private/bubble-cleared-120.state --frames 0 --dump-ram sfc-sa1-partition-20261009/boundary/private/anchor-ram.bin
```

The runner captures `boundary/resources/dump-anchor.log`. Both that private log and `boundary/private/anchor-ram.bin` are required by `boundary/contract/extract_boundary_contract.py`: it cross-checks anchor clock/register identity, not just the RAM file. The state SHA-256 is `6c7f7844db90268c5b2cc22804aa348460bd3d26232b0666fa77e0e35987383d`. Zero frames means no added game execution. The published resource JSON records the actual command and caps; it does not include the RAM/log contents. Do not rerun this command over existing evidence files.

`verify_saved_isolated.py` rechecks all 29 stored isolated runs without running the emulator. Published historical aggregates rename `full_final_memory_guards` to `full_nonstack_final_memory_guards`, list stack exclusions, and preserve the original aggregate SHA-256 in an explicit post-measurement clarification. This fixes metadata wording, not measurements. The exact source-script/data hashes in older rows remain historical.

# Gradius III: cold-boot resident SA-1 trial (2026-10-16)

## Result and limits

The [prior saved-state-only resident experiment](GRADIUS3_STAGE6_RESIDENT_DISPATCH_2026-10-16.md) now has an in-ROM startup migration. The trial starts from power-on, accepts ordinary menu/controller input, and needs no host RAM injection or prebuilt saved state. Two owner-only builds are provided:

- Normal start: original stage order; OAM on SA-1, and full main dispatch admitted only for logical stage 6, main state 4/substate 6.
- Plant practice start: the same runtime, with an explicit ROM-side new-game stage selector for logical stage 6. This is the direct trial for the accelerated plant workload. It is not an invincibility patch.

This is a bounded playable trial, not a whole-game compatibility claim. Other stages retain SCPU main dispatch but use the relocated resident RAM model, so untested paths can still need relocation fixes. The owner explicitly did not require every scene to be checked. Real SA-1 hardware, all levels/bosses/endings, two-player modes, game-over/continue, and soft-reset combinations are not certified. Do not load old unmodified-ROM saves into these builds.

The independent implementation continues to use only the owner's verified Japanese source ROM. No third-party SA-1 port code or assets were copied; external-port licensing remains unverified.

## Build identity

- Source: 524,288 bytes, SHA-256 `47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043`.
- Normal: 4,194,304 bytes, SHA-256 `6970833fe2409e442d6431155ef0bca165a6dcea2e04c721c25d2215467eeda7`.
- Plant practice: 4,194,304 bytes, SHA-256 `03978517b3be7c54865a733a65237be67fdb9fd3c2854726f050304f3f9b9c80`.
- Core: official bsnes source revision `78474e5d39f58872dc21aca18cf9eb583b147fe7`, with the existing research observer hooks, CPU/SA-1 at 100%, fast hacks disabled and deterministic entropy/seed.
- Each emulator run: one core, nice 10, 90-second wall limit, 2 GiB address-space cap, no runtime network. One emulator at a time.

## In-ROM design

Original initialization runs with its original RAM mapping. At $00:81C2 the ROM masks NMI/IRQ/DMA/HDMA, halts the SA-1, and migrates all 128 KiB WRAM into linear BW-RAM. Only typed bank fields are converted from $7E/$7F to $40/$41. The startup queue is empty at this boundary; no arbitrary in-flight queue migration is claimed.

A small IRAM stub changes the ROM windows without tearing the current instruction stream. The SCPU resumes at $00:81C2 with D relocated by $6000. The worker runs from IRAM with native 16-bit widths and a separate stack. Its mailbox selects either full stage-6 dispatch plus OAM, or OAM alone after the SCPU executes the original main dispatcher. NMI/DMA publication stays on SCPU. The startup prologue preserves the observed boot ABI, not arbitrary incoming status widths.

The resident transform now includes observed cold-boot/menu/loading/death paths, structural zero-fill moves and RAM DBR constructors, HDMA register writes that must remain hardware addresses, and typed graphics destination-bank conversion. A statically reviewed pause/power-up family adds non-indexed RAM fields, indirect-jump scratch operands, and cloned long calls. Inventories are instruction-site lists, not global byte substitutions.

The mixed object/ROM descriptor reader is relocated into owned helpers because the same indexed instruction reads low RAM and high ROM. Helpers are valid for the observed M16/X16, DBR=1 contexts. The runtime observer explicitly rejects width/DBR mismatches and the unsupported effective address $1FFF word-crossing case. This is not a general arbitrary-address translation library.

## Validation

Machine-readable aggregate evidence is in [coldboot-summary.json](../experiments/gradius3-sa1-rom/results/coldboot-summary.json). Raw owner ROMs, saves, memory dumps, audio payloads, and framebuffer captures remain private.

- Fresh power-on: migration comparison, title/menu, controller navigation into stage 6; no external RAM writes. The migration comparison excludes only the 10 stack bytes used by the prologue, checks the other RAM bytes and typed banks, and verifies the resumed register ABI.
- Pause/resume: controller Start at frames 10 and 130; pause remains set for 120 frames while world timer stays exactly 26, then resumes at 27. An incorrect pause-sequence input is also exercised.
- Natural unpowered death/respawn: right-only controller movement, no fire, no power code, no invincibility or RAM pokes. Death state 7 transitions through states 8/12/1/3/4/5 and returns to gameplay state 6. These lifecycle paths run on SCPU as designed.
- Powered gameplay input: 600 frames of an explicitly identified in-game power-code/controller fixture, distinct from the unpowered death test.
- Independent PPU publication observer: every admitted publication checks exactly 544 OAM bytes and 512 palette bytes, verifies BW-RAM source banks and byte equality. This checks the observed DMA payloads; it does not certify every VRAM/HDMA effect.
- Audio: nonzero output during normal startup/gameplay; observer-on/off exact audio sample hash and count; existing dense-fixture audio payload/completion comparison retained. No claim of universal sound timing equivalence.
- Observer noninterference: fresh boot with observers on/off produces identical serialized core state, BW-RAM, IRAM, final framebuffer, audio count/hash/energy. The frontend neither seeds nor edits candidate RAM.
- Strict prior fixtures: completed-update canonical entry/exit state and ordered work-pass events still match the prior baseline across the whole common prefix; original ABI/DMA/HDMA/context guards and audio comparisons remain required. The fixture adapter is explicitly separate from the normal cold-boot frontend.
- ROM tool tests: 49 passed, none skipped with the privately supplied matching source. Source bytes are not part of the tests in Git.

Visual inspection confirms title/selection screens and gameplay HUD, ship, stars and power-up bar. Finite dense scenes are separately state/work-equivalence checked. No full-level completion is claimed.

## Failures found and corrected

Earlier trial runs deliberately remain in private evidence. A blanket low-operand heuristic incorrectly relocated ROM-indexed reads; the inventory now requires observed effective RAM addresses, and the mixed descriptor block uses typed runtime selection. Later enemy/death calls exposed unrelocated long-call targets, which were added at verified original instruction boundaries. Static review found additional pause/power-up branches and indirect-jump scratch operands, now included.

An initial PPU observer sampled completion two bytes too early, falsely reporting short publications; the observation point was corrected to the post-DMA instruction and all later checks were rerun. The finite fixture adapter initially broke FastROM aliases in the expanded 4 MiB image, then synchronized the CPU mid-remap by writing MMIO from the paused host. It now preserves the old alias and performs remapping through actual CPU instructions in IRAM. These were harness defects, not passing game evidence.

## Reproduction

From `experiments/gradius3-sa1-rom`:

```sh
python3 tools/build_coldboot_resident.py --source /private/gradius3-jp.sfc \
  --output private/normal.sfc --report private/normal-build.json
python3 tools/build_coldboot_resident.py --source /private/gradius3-jp.sfc \
  --output private/plant.sfc --report private/plant-build.json --plant-start
SFC_OWNER_SOURCE=/private/gradius3-jp.sfc SFC_SOURCE_ROM=/private/gradius3-jp.sfc \
  SFC_OWNER_ROM=/private/gradius3-jp.sfc python3 -m unittest discover -s tools -p 'test_*.py'
```

Build the cold-boot harness with `tools/build_coldboot_resident_harness.py UNIQUE_TAG`, supplying the same `SFC_BSNES_WORK`, `SFC_KERNEL_WORK`, and `SFC_BOUNDARY_WORK` object trees used by the prior experiment. The fixture adapter has a separate `build_coldboot_fixture_harness.py`. `run_coldboot_trial.py --help` describes bounded execution with explicit ROM, `source/coldboot-sa1.bml` manifest, private IPL, input, output prefix and optional own saved state. Source inputs are under `inputs/coldboot-*`. `check_coldboot_accesses.py` rejects observed unintended original-WRAM accesses. For true boot runs only, `--allow-original-startup` explicitly exempts original initialization contexts (region 0, D below $6000), whose use of WRAM before migration is intentional. That exemption is not used for continuation runs; it does not replace the runtime counters or typed stack/move review.

Inventory regeneration is a research step using private audit TSVs and the exact owner source; it is not necessary for a normal rebuild. A newly observed instruction must still be reviewed rather than treating trace coverage as complete static proof.

## Distribution

Git stores implementation, inventories, controller inputs, aggregate evidence and this report only. The ROM/BPS/README package belongs only in the previously authorized owner-only Drive folder. Prior packages are retained. Neither raw game data nor the private package is published as a GitHub release.

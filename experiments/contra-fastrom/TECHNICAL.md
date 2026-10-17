# Contra Spirits JP: scoped FastROM v0.1

An early owner-private playable patch. The 1 MiB Japanese revision-0 original remains preserved. The source ROM, generated ROM, save states, screenshots, disassemblies, emulator binary and raw traces are not repository artifacts.

## Implementation

- Source SHA-256: `61f42097ef04b8c0605fad8f994e8ed14a7a6408abf33a02b9a71b5049efca21`.
- Candidate SHA-256: `d39cd7fa8a5f89f2f65a7b6adf7fcbede07549de2cf6399e0852cf80a1a531e0`.
- Same-layout SlowROM control: `bf3e41e69434e0dfaf8df636da6aeb3289a7241d4ec75f5dd6060e2cd3261b35`.
- 44 changed bytes. Both original reset paths enable MEMSEL using guarded free-space trampolines; original accumulator, flags and DBR behavior are preserved. Header speed bit and checksum are updated.
- Seven existing JSL callers now enter identical ROM mirrors at `$80:E91B`, `$80:E939`, or `$80:E944`. Routine bytes `$E91B–EB7E` are unchanged. These routines prepare player/object sprites and include original object-update handlers, rather than replacing gameplay logic.
- All 297 decoded instructions and 59 local edges were audited. Local JSR/RTS stays within bank80. No PHK or stack-relative access occurs in this region. The original explicit JSL `$00:EABF`, full 24-bit handler table, data banks05/06, and handler destinations remain intact.
- No game-speed multiplier, enemy/weapon/content change, stage-order change, SRAM addition, DMA redesign or SA-1 conversion.

## Measured result

Natural 2 PLAYERS A controller replay reaches the first street's vehicle explosion. Both ROMs resume the same original state after 160 replay frames, then receive identical constant right+fire inputs on both controllers for 360 video frames. No RAM gameplay edits are used. The initial source state was reached through ordinary menus and input.

| Measure | Original / slow control | FastROM |
|---|---:|---:|
| Video frames | 360 | 360 |
| Game updates | 346 | 360 |
| Busy NMIs (update misses) | 14 | 0 |
| Common logical jobs with equal input/output | 1,038 | 1,038 |
| Elapsed clocks for that same job prefix | 30,522,622 | 26,546,632 |
| Observed correct return-PC checks | 1,038 | 1,080 |

The window gains 4.05% more game updates. Same-work elapsed job cost falls 13.03%. These are different measures, neither a whole-game multiplier. Jobs are measured from entry to immediately before RTL, including nested original handler work. Input/output digests cover WRAM `$0200–11DF` (players, objects, bullets and OAM), not every byte of machine state.

### CPU, DMA/PPU and deliberate waits

Both low-speed-control and fast runs make exactly 1,886,970 eligible mirrored-ROM reads across the 1,038 common jobs. Switching those accesses from 8 to 6 master clocks saves 3,773,940 CPU ROM-bus clocks. Elapsed job savings are 3,975,990 clocks; the difference includes HDMA/DRAM-refresh scheduling effects. Concurrent DMA/HDMA events occur within the measured intervals, so 13.03% is not described as a CPU-only instruction saving.

DMA/HDMA bandwidth, PPU clocks and video frequency are unchanged. Actual high-ROM reads outside the audited target are zero in the representative test. The main idle loop and APU handshake loops were profiled but deliberately left alone. Loading/transition busy NMIs are not counted as demonstrated gameplay slowdown reduction.

## Finite validation

- Original versus same-layout slow control: 1,800-frame one-player sample and 360-frame heavy sample match video, audio hashes/sample counts, transfer streams and update counts exactly.
- One-player movement/shooting/jumping through death and the continue screen: 1,800 video frames all match; 3,342 input/output jobs match; elapsed job cost drops 12.75%. This sample has no gameplay update gain.
- Cold boot through that normal-play/continue sequence: final-ROM 2,700-frame video matches the original 900+1,800 replay.
- No-input boot/opening: all 3,600 video frames and game-update counters match. Two cumulative DMA boundary samples differ temporarily; subsequent and terminal transfer digests match. These are timing boundaries, not missing payloads.
- Pause/resume, weapon switch, bomb, movement and jump: 600 frames; all 1,440 common jobs match. Fast run completes five extra updates after the bomb; its two extra trailing APU writes explain unequal total command counts. The 170-command common prefix matches.
- Heavy sample: all 1,038 common job outputs and return PCs match. At equal reported update numbers, 356/360 frame comparisons match; all four differences are original busy-NMI boundaries. An update counter marks entry, not necessarily completed rendering. This is not advertised as perfect frame-by-frame raster equality.
- Heavy audio: all 115 command address/value pairs match in order. PCM and command onset timing are not bit-identical. No exhaustive listening equivalence is claimed.
- Observer-on/off: the final CPU/DMA-separated frontend has identical video, audio hashes/sample counts, update counters and serialized full state. DMA counters are intentionally absent with observers off.
- Static audit, exact-ROM rejection guards, checksum/range tests, independent IPS roundtrip and package-ROM hash checks are required before delivery.

The exploratory 6,000-frame demo scan hit its 90-second process budget while other bounded jobs shared a core. It is not treated as a passing test. The completed 3,600-frame opening and explicit ordinary-input samples are the release evidence. There is no full-game gate added for this early playable request.

## Reproduction

Python standard library, the lab's existing pinned accurate bsnes source/core objects and the owner's 64-byte IPL are required. All emulator speed hacks and CPU/SA-1 overclocks are disabled (100%). No external ROM downloads are performed.

```sh
python3 tools/build_patch.py /private/original.sfc /private/fast.sfc
python3 -m unittest discover -s tools -p 'test_*.py'
SFC_IPL_ROM=/private/ipl.rom python3 tools/reproduce.py /private/original.sfc \
  --upstream /private/pinned-bsnes --core-build /private/core-objects \
  --output /private/new-contra-replay
```

The reproduction output directory must not already exist. Each emulator run is bounded to one CPU core, 2 GiB address space and 90 seconds; frontend compilation uses the pre-existing lab core objects. The core corresponds to official bsnes commit `78474e5d39f58872dc21aca18cf9eb583b147fe7` plus the lab observer hooks. Rebuilding it is documented in [`../goemon-rev2/recovery/RECOVERY.md`](../goemon-rev2/recovery/RECOVERY.md), with exact modified-source hashes in [`../goemon-rev2/recovery/source/observer-provenance.json`](../goemon-rev2/recovery/source/observer-provenance.json); see `results/build-provenance.json` for the actual source/object hashes used here. `results/validation-summary.json` holds numeric comparisons. A separate fresh-output replay rebuilt the ROMs and frontend, completed all 17 bounded emulator runs and passed the same release gates. That replay used the immediately preceding observer frontend; a final focused CPU/DMA-separated observer-on/off replay verifies unchanged state and the same CPU-bus count. See `results/reproduction-summary.json` and `results/reproduction-provenance.json`. `tools/audit_static.py` independently decodes the unchanged region using the same source disassembler definitions.

## Limits

No uninterrupted full playthrough, later-stage/Mode7 coverage, every object handler, every boss, 2 PLAYERS B, hardware or other-emulator compatibility is claimed. The static local audit does not prove that every unvisited dynamic handler ignores return-address bank bytes. The early playable is meant for owner feedback. Existing ROM save states should not be reused; start the patched ROM normally.

Implementation/probe code: GPL-3.0-only, following the lab's existing code and pinned bsnes infrastructure. Commercial game content is not licensed or redistributed by this repository.

# Gradius III JP: stage-six collision FastROM experiment

2026-10-15. Existing live SA-1 OAM v0.1 remains the baseline. This additional experiment targets the owner's report of slowdown around the plant-stage tentacles. It is a bounded emulator-validated experiment, not a claim of complete slowdown removal or hardware validation.

## Change

Only while RAM stage value $0086 is 6, the common collision pass called at $00:BC89 runs from a source-derived FastROM clone. The complete $00:EA7A–EEB0 control flow (1,079 bytes, 474 reachable instruction sites) is copied to file $86A7A and called at $90:EA7A. Eight internal JSL operand bank bytes change from $00 to $90. Relative branches, same-bank absolute jumps, calculations, hitboxes, enemy counts, animation and movement code are unchanged. External helper calls remain at their original locations.

A 46-byte wrapper at $10:A200 preserves A/P around stage selection and MEMSEL writes, enables $420D only for this pass, then restores it to zero. Other stages tail-call the original routine; they incur the small stage-test overhead. This is a plant-stage-wide collision optimization, not an enemy-type-specific collision change. It assumes the exact 1MiB SA-1 ROM mapping, native mode and the original caller's DP/DBR contract. Do not transplant it blindly to a larger ROM or another revision.

Stage order is not RAM index+1. The original progression table at $01:A1A0 follows 0→1→2→3→5→6→4→7→8→9. Index5 is the fire stage and index6 is the requested plant stage. The tentacle roots spawn six type $84 segments and one type $85 tip.

## Measured results

Pinned bsnes 78474e5d39f58872dc21aca18cf9eb583b147fe7, emulation100%, accurate PPU/DSP, no overclock/FastMath/DelayedSync/Hotfixes. Each comparison uses the same serialized starting state, continuous B input, and 600 emulated frames. The main performance windows use the existing four-option/power-up preparation and invincibility pokes. Counts are game-update entries, not video FPS or wall-clock emulator throughput.

| Window | OAM v0.1 updates | Candidate updates | Increase | Busy frames before→after |
|---|---:|---:|---:|---:|
| Two-tentacle opening |355|371|4.51%|245→229|
| Following tentacle window |358|368|2.79%|242→232|
| Denser following window |280|297|6.07%|320→303|
| Fire-stage fallback control |467|467|0%|133→133|
| Invincibility cleared/death sequence |553|555|0.36%|27→25|

The last two rows are regression checks, not the requested heavy-scene performance estimate. Death reduces the load and is not comparable to surviving through the tentacles. Results apply to these prepared scenes and this baseline, not every weapon configuration, the boss, a complete playthrough or real hardware.

A/B/A repeated baseline returns exactly355 updates and identical complete captured WRAM. Earlier candidates were not selected: a tentacle aim normalization candidate yielded355→359 updates; FastROM for only the main collision routine yielded355→365. The selected full-clone candidate does not include the aim rewrite.

## Validation and boundaries

At each game-update entry ($00:829E), 128KiB WRAM is captured. For the first two tentacle windows, all corresponding355/358 snapshots match outside the CPU stack region $1D00–1DFF. The fire control matches for467 snapshots with the same exclusion. The denser window and death sequence additionally differ in the original audio-transfer state $1F00–1F31 and circular decompression buffer $3800–3BFF. These regions are live state, not safe scratch space, and are not erased or normalized by the patch or comparison.

The audio state can affect completion waits and command issue. Therefore this report does not claim complete game-state equivalence by merely excluding it. Additional ACK-stream/completion checks are recorded below.

Collision entry/exit register traces in the denser and death windows match across corresponding calls except for the caller's instantaneous stack position. Each individual call restores S/D/DBR exactly. MEMSEL is zero at every observed collision entry/exit. The original OAM context/DMA0 restore guards report zero failures. The early guard implementation also sampled the common return label after enemy-only frames; those stale-entry counts are not ABI failures and are not used as acceptance evidence. The corrected guard requires an active matching collision entry.

Six new builder tests pass: exact reproducibility, checksum, changed-region bounds, clone byte identity except the eight bank bytes, stage guard/fallback encoding, and rejection of a different baseline. The eleven existing ROM tools tests also pass. The BPS reproduces the candidate exactly from the clean owner ROM;1,721 relocated game-code bytes use SourceCopy rather than literal game code in the patch. Patch size1,029 bytes.

## Reproduce

From `experiments/gradius3-sa1-rom`:

```sh
python3 tools/build_stage6_collision.py /private/gradius3-jp.sfc private/stage6-collision.sfc
SFC_OWNER_ROM=/private/gradius3-jp.sfc python3 tools/test_stage6_collision.py
python3 tools/make_stage6_bps.py /private/gradius3-jp.sfc private/stage6-collision.bps --report private/stage6-bps.json
```

Source SHA256:47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043 (524,288 bytes).
Baseline SHA256:d3be649c1e26c62cab0f3091dfa80cb7107169646526df3c3bbfd55183b9e124.
Candidate SHA256:913b25be957538689b15475168f68f7547d3a80fce5d02aaec2aa9c504afeaf5 (1,048,576 bytes).
BPS SHA256:5c29891f11637e749082d679c12fb27509aa49d26ff3809e668b6f554e70410e.

The harness builds against the same existing bsnes/kernel/boundary object set as OAMv0.1. Apply the read-only MEMSEL accessor with `tools/patch_stage6_probe_header.py` to the boundary source's `bsnes/sfc/cpu/cpu.hpp`, then use `tools/build_stage6_collision_harness.py TAG` with the same SFC_BSNES_WORK/SFC_KERNEL_WORK/SFC_BOUNDARY_WORK environment variables. The accessor changes no structure layout or emulation behavior. Each execution is one CPU affinity, nice10,90seconds maximum,2GiB address-space limit; no runtime network.

Original ROM, generated ROM, raw WRAM, emulator states, screenshots, audio data, IPL and executable binaries are private and excluded from the repository. Authored tools are GPL-3.0-only. Original game rights remain with their owners.

## Audio transfer follow-up

Three complete transfers were traced separately: the denser-window job (641 payload bytes to APURAM$3C00), death sound/job (497 bytes to$3000), and restart job (2,209 bytes to$3000). In each pair, the request ROM pointer, all five control words, the complete ACK-confirmed payload sequence, final completion ID, and APURAM payload bytes at normal completion match exactly. No abort event occurred in these three jobs.

The denser job starts at game-update177 in both runs and completes at238 versus227; its NMI counts are408→529 versus384→483. The death job completes at172 versus171, and restart at260 in both. Thus transfer completion timing is genuinely earlier in the faster run, not byte-for-byte state equivalence. The measured transient buffer/flag differences are accounted for by these asynchronous transfers; they are not missing or altered payloads in the observed jobs. This is not an exhaustive audio waveform or all-scene guarantee.

Audio tracing is passive: with and without its additional observer, the corresponding baseline/candidate WRAM, IRAM, screenshots, serialized states and complete update-snapshot streams are exactly identical for both tested scenes. See [audio transfer evidence](../results/2026-10-15/gradius3-stage6/audio-transfers.json).

A fresh600-frame candidate cold boot also completes successfully. Initial title rendering and the original OAM restoration guards show no detected failure. A full boss encounter, unassisted whole-game run and real hardware remain untested.

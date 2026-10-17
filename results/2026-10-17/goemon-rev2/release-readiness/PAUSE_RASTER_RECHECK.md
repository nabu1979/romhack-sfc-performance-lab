# Goemon Rev 2 v0.2: fresh paused-state raster localization

2026-10-17. This is new local verification of the unchanged v0.2 candidate, not a repeat claim from the historical night test. No ROM bytes or source code were changed.

## Conclusion

The paused Ryujin Pond test reproduces a small cosmetic color-boundary difference at the **far-left decorative metal trim of the bottom HUD**. In the tested 300-frame window every original/candidate video difference is inside output x0–15, y394–395 (512×480 output), at most 8 native horizontal pixels on one native scanline. This bound contains decorative border only. It does not contain the remaining-life text/number, face icon, actors or terrain.

A maximum-block-extent sample at replay frame 1 was captured and inspected at full size and 4× nearest-neighbor magnification. Exactly 16 output pixels differ: x4–11, y394–395, equivalent to 4 native pixels × 1 scanline. Those pixels are RGB (115,115,115) in original versus (255,255,255) in candidate, on the white/gray top bevel of the metal frame. The candidate's region is brighter, not missing game information. The 2-frame capture replay matches every AV CSV field of the first two frames of the 300-frame traced replay.

This provides an objective reason to classify this sampled paused-state difference as cosmetic, not evidence of obscured required information or gameplay corruption. It is still a real visual difference. These stills do not establish that flicker is imperceptible at normal speed, nor establish absence elsewhere in the game.

## Controlled conditions and results

- Same existing controller-generated `lake-pausemenu.state` loaded into source, same-layout SlowROM control and v0.2; MEMSEL restored to 0, 0, 1. No RAM edits or synthetic states.
- Input: none for 300 frames. Every observed frame remains mode 6, state 10, scene_kind 3, pause 1, pause_phase 1. There are zero gameplay dispatches. This is held pause, not ordinary unpaused gameplay.
- Source/control: all AV CSV fields are equal; all block hashes, low RAM snapshots, final WRAM and branch trace are byte-identical.
- Source/candidate: 110/300 video hashes differ, represented by 154 changed 8×2 output blocks. All blocks lie in x-block 0–1, y-block 197. Other AV CSV fields are equal except PC and fastrom. Thus selected state/counters, frame counter, DMA count/hash and PCM sample count/hash match in this window. This PCM result is not a listening check.
- All three PPU trace files contain 222,300 records. Source/candidate recorded frame/address/value/order are identical; 214,770 records have different timing. Example frame 1: color-math register $2131 receives $00 at v189/h1340 original versus v189/h1304 candidate. The changed timing is consistent with the one-line color boundary moving relative to pixels. No broad rendering-register rewrite is warranted by this observation.
- Raw low-RAM snapshots are **not** byte-identical between source and candidate (8,419 differing byte observations across 300 frames). Differing addresses are $0094–$0095 and a subset of $1ED5–$1EFA. The latter lie in the CPU stack region. This report does not claim full RAM equivalence or independently identify $0094–$0095. The full address list is in the JSON. Branch trace is byte-identical. Source/control raw RAM does match.
- Each run used the existing `run_bounded.py`: one affinity core, nice +10, 2 GiB address-space limit, 90-second process limit. All three complete successfully in approximately 11 seconds. Probe SHA-256: e9b8bb2f2665f9be78209da3960faef89e20cccfd43ce9e2091dc356e05df0ae.

## Historical night and pause results are separate

The older distribution's `VALIDATION.md` and `v02-observed-results.json` report:

- **Unpaused night:** 146 differing frames out of 600, all changed blocks within x0–31, y78–79 (at most 16 native pixels × 1 scanline), near the upper screen/HUD-background boundary.
- **Pause/resume:** 40 differing frames out of 300, 135 paused frames, block bound x0–15, y394–395. Its captured first mismatch at frame 7 was only x4–5, y394–395 (4 output pixels).

Those are different locations and test conditions. The old night raw files/images are not available in this reconstruction. The old report says the inspected thin background/UI border did not obscure actors or information; that is a historical observation, not a new independent night-image review. Do not conflate its 146/600 count with this new held-pause 110/300 count or claim the new test closes night ordinary-play validation.

The existing 600-frame stationary stage-eight and stage-nine replays have zero video differences. Stage-eight's purple/starry background alone does not prove it activates the historical night color-math condition.

## Reproduction and evidence

`pause-raster-results.json` is ROM-free and contains complete run arguments, SHA-256 inputs, bounded execution reports, comparison counts, all mismatch frame indices and the historical/new distinction. `analyze_pause.py` recomputes the aggregate from private outputs. `replay_pause.py` reruns the three conditions with a provided recovery directory and a new output directory; it never writes into the source/recovery tree and refuses an existing output directory. Inputs are an empty controller file.

Private visual evidence (do not publish): `pause-frame1-source.ppm`, `pause-frame1-fast.ppm`, and `pause-frame1-comparison.png`. The first two are exact emulator outputs; the last is labeled side-by-side full-size output plus 4× nearest-neighbor crops. Raw RAM, save states, trace streams and images remain private. This report and its JSON do not supply a commercial ROM or copied game assets.

No hardware test, other-emulator test, full-game test, normal-speed perceptual visual judgment or audio listening is claimed. v1.0 acceptance remains subject to the parent release gate.

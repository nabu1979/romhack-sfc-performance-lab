# Goemon Japanese Rev 2: measured stage-six slowdown

2026-10-17. This is a bounded, emulator-measured improvement, not a claim that all slowdown is removed or that the whole game is regression-free.

## Result

Normal gameplay in stage six's valley reproduces missed game updates. In a 65-output-frame window, the original and same-layout SlowROM control each perform 62 gameplay dispatches and take three busy-NMI paths. The OAM FastROM candidate performs 63 dispatches and takes two busy-NMI paths. Extending the same input to 300 output frames preserves the gain: 297 versus 298 dispatches, three versus two missed updates. One missed update is avoided in this particular five-second window. The tiny count does not support a whole-game percentage claim.

Original crossing NMIs start at frames 35, 37, 41 and take 453,040, 377,374, 364,038 master clocks. Candidate crossing NMIs start at 35 and 37 and take 436,574 and 362,344 clocks; the third update takes 345,344 clocks and finishes within frame 41, avoiding the busy NMI at frame 42. Original/fast inputs and the initial original save state are identical; only the candidate's expected MEMSEL=1 setting is established after loading that state. Cold-boot initialization was checked separately.

Two other valley cases retain their missed updates: one versus one over 55 frames (maximum 406,744 to 399,172 clocks), and three versus three over 100 frames (396,274 to 385,694). Faster work does not always save a frame.

## Why this is gameplay slowdown

All measured valley windows have mode 6, state $0070=10, scene kind 1 and pause 0. At each busy branch, $003C=1 and $1E2A=0; this is the unfinished normal update, not the intentional $003C=$80 wait or a scene transition. The corresponding NMI starts in one output frame and returns in the next. The $003A counter alone is not treated as gameplay FPS; dispatch $B0D1, busy branch $80F3 and measured entry/return times agree.

The same-layout SlowROM control has the candidate's high-bank OAM call and header but retains MEMSEL=0. Its 65-frame video, cumulative audio sample/hash, DMA and selected gameplay counters match the original exactly, and it retains all three missed updates. This isolates the gain to faster execution rather than call layout.

Turning instruction/transfer observer hooks off leaves each ROM's 65-frame video, audio and game counters unchanged. Disabled DMA counters are excluded from this check. No observer-induced behavioral difference was detected.

Original and fast video/audio/DMA/counters match through frame 41. Video and game-counter differences begin at frame 42, when the candidate avoids a missed update. Comparing candidate frames 43–63 with original frames 44–64 gives 20 exact video hashes out of 21. Frame-index equality after saving an update is not a valid requirement; nevertheless, this limited alignment check is not a proof of all game-state equivalence. The lone alignment mismatch is candidate frame 50, coinciding with the left-input release boundary. This is consistent with changed input-sampling phase but does not prove the cause. Audio sample count and cumulative audio hash match for this 65-frame case.

## Reproduction

`stage6-route.json` records the chain of ordinary controller-input segments from cold boot to `valley-gap2`. Input files are represented in `stage6-inputs.json`; no ROM, save state, screenshots, map assets or raw game-memory/audio dumps are distributed. The route uses the game's normal long-diary password UI, then walks through town and climbs the mountain/valley. It makes no game-state or inventory RAM edits.

The stage-six password was found at https://120en.net/yukihimememo.html and accepted by the actual Japanese Rev 2 game. Route references: https://i-njoy.net/gg1_m06.html and https://i-njoy.net/gg1_d06.html. External map images were kept private and are not included. The user's observation that stage one is not a useful slowdown target motivated this later-stage test; it is not presented as proof that every stage-one scene is slowdown-free.

Run source/control2/fast2 for 65 or 300 frames with `jumpleftlong` from the reproduced `valley-gap2` state. Set `SFC_TEST_MEMSEL=1` for fast2 only when loading the original state; normal patched cold boot sets MEMSEL itself. Run `analyze_stage6.py` to regenerate the summary. Each run records ROM/input/state/executable hashes and resource bounds. bsnes CPU overclock is 100%; fast PPU/DSP/hotfixes are disabled.

## Limitations and release status

The patch is still an experimental, narrowly scoped OAM FastROM optimization. Previous night-town tests show a timing-dependent left-edge raster difference confined in the measured case to 16 native pixels on one scanline. Audio timing/retry counts also differ in that scene, although normalized APU command sequences match. See AUDIO_AND_RASTER_REVIEW.md. No claim of perceptually identical audio, hardware validation, whole-game completion, or boss coverage is made. The stage-six result establishes real update-count benefit without removing these limitations.

## Cold-boot route check

A separate candidate run replayed 14,768 frames from power-on through the normal diary menu, stage-six town, mountain and valley. MEMSEL becomes 1 at initialization and remains 1. The diary/password menu images match the original route, but town NPC placement diverges beginning in segment 5; the cause (for example timing-sensitive game randomness) has not been isolated. The long original input script consequently takes a different route through encounters and ends in state 22 after a fall, not the original `valley-gap2` state. This confirms ordinary cold-boot access to the later stage, not identical whole-route gameplay or a controlled end-to-end performance comparison. The matched-state comparisons above remain the performance evidence. `coldboot-stage6.json` records the segment differences, including this unsuccessful identical-state replay.

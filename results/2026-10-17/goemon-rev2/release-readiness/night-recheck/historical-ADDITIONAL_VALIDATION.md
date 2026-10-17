# Additional bounded validation, 2026-10-17 03:34 UTC

Candidate remains fast2, SHA256 372b55a4f84881d085a519a885b0d4c3f7f35ee5273cc6965b9a2534fd111928.
This is a CPU-budget improvement, not a measured FPS improvement or a full-game certification.

## New coverage
- Japanese Rev 2 accepts controller 2 A during ordinary play. Two-player HUD and Ebisumaru were visually confirmed.
- Matched two-player movement/attack/jump for 2400 frames: every rendered frame, ordered DMA data, game mode/state/pause and dispatch counter matched. Both completed 2400 normal play updates, zero busy NMIs.
- NMI duration: original mean 224142.641 / median 223317 / max 325100 master clocks; fast2 mean 216673.943 / median 215918 / max 316198. Mean reduction 3.33%. This scene did not drop frames.
- Night-town to game-over, 600 frames: mode/state/dispatch and DMA data matched throughout. State changed from 10 to 13 at frame 196. Game-over was visually confirmed; its cause has not been established.
- Start from game-over returned to ordinary town play in both builds. All 600 video frames and game-state counters matched. DMA cumulative boundary differed for one frame and then reconverged.
- Audio cumulative hashes and per-video-frame sample counts are not identical. Raw sample analysis is ongoing; do not label this as either corruption or verified audio equivalence.

## Raster difference localized without masking
All 600 night/game-over frames were compared with 8x2 output-pixel block hashes.
137 frames differed. Every changed block was on y=78..79 and x=0..31 in the 512x480 output. No differences elsewhere were observed in this test. This is 16 native pixels on one scanline.
A seven-frame rerun captured frame 6: exactly 64 output pixels differed, bounding box [0,78,31,79].
All 6811 ordered frame/address/value PPU/APU-port writes matched. Color math register $2131 switched at v=32:
original h=[62,50,58,48,52,56,44], fast2 h=[62,60,82,60,60,56,90].
Thus the original already has instruction-boundary raster jitter; fast2 changes its phase/extent in the left edge. A broader visual regression is not established. No mask was used to count full-frame mismatches.
The earlier 16-output-pixel exclusion was too narrow. This explains adjacent residual differences in this new reproduced case; it does not retroactively reconstruct unavailable earlier captures.

## Reproduction and evidence boundaries
The source/frontend used for the two-player, game-over and restart measurements had binary SHA256 7df18c94d1b91956d792b8d187a79363ad7a77768ad1e713d0e3c5089daf49f3.
The current frontend additionally supports optional SFC_AUDIO_RAW (binary native double stream) for ongoing audio diagnostics, so its binary hash differs.
SFC_P2_INPUT supplies a second input file. run.py records that input's SHA256.
inputs.json contains controller events, not game assets. ROM, IPL, emulator states, raw RAM, audio and screenshots are intentionally private.
The public official IPL source is libretro/bsnes2014 target-libretro/libretro.cpp; the locally extracted 64-byte SHA256 was c95f88b299030d5afa55b1031e2b5ef2dff650c4b4e6bb6f8b1359436521278f.
Core reconstruction reversed the four earlier local hooks, verified all 561 pinned original Git blobs, then applied observer.patch. Unchanged Oct 9 objects were reused locally; the portable build_probe.py compiles every unit.

Controller timeline for available matched checkpoints:
boot: 1200 none, cold start.
enter: 1200 startskip from boot.
p2join: 300 none from enter, SFC_P2_INPUT=p2join.txt.
stress-source/fast: 2400 p1stress from p2join, SFC_P2_INPUT=p2stress.txt; fast sets SFC_TEST_MEMSEL=1.
Night route from enter: east 1800; gate 600; door 600; cross 600; west 1200; temple 1200; lowwest 1200; highwest 1200; approach 300. Each uses its same-named input and preceding state.
templedoor/game-over: 600 templedoor from approach.
restart: 600 startskip from templedoor.
Names temple/templedoor describe navigation attempts, not proof of entering or beating the temple. No boss or full-game validation has been completed.
All run processes were bounded to one affinity core, nice 10, 2 GiB address space and 90-second CPU/wall timeout. No timeout occurred.


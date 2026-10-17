# Goemon Rev 2 v0.2: night raster evidence reconstructed

2026-10-17. Candidate ROM is unchanged, SHA-256 `5c43f5fd5a11d3610a6a2b251de1537f989f52e379f8a1f2e372b6c35831f069`.

## Result and visual meaning

The historical night result has now been independently recollected through the preserved normal-input route. Original versus v0.2 reproduces **146 differing video frames and 264 changed blocks out of 600 frames**, exactly the old v0.2 aggregate. Every changed block is within output **x0–31, y78–79** in the 512×480 output: at most **16 native pixels on one native scanline**. No differences elsewhere in these 600 full video frames were excluded or masked.

This region is **decorative background**, not empty space. The full-size and 8× nearest-neighbor still at frame 6 shows a thin color boundary across the upper-left temple-building decoration. The frame-196 still shows the corresponding boundary across bamboo/sky farther along the background. The difference does not overlap the inspected player's/enemies' visible bodies, walking ground, or required HUD faces, health, time, lives, money, or text. All other output pixels in each captured frame are identical. The observed difference is a small background color-boundary artifact, not missing actors or unreadable information in these samples.

The stills and all-frame bounds do **not** establish that the repeated line-color change is imperceptible at normal speed. No normal-speed perceptual judgment, hardware test, whole-game guarantee, or audio listening is claimed.

## Retrieval provenance: no invented state

The previously unavailable night save state was recreated from the exact original ROM with ordinary controller input only. The route is explicitly recorded in the preserved [ADDITIONAL_VALIDATION.md](https://github.com/nabu1979/romhack-sfc-performance-lab/blob/ef3ae2a1808af84e488468d3deb46aa217888af5/results/2026-10-17/goemon-rev2/ADDITIONAL_VALIDATION.md).

This run began with the already verified original 1,200-frame no-input cold-boot checkpoint. Its original argv specifies source.sfc, 1200 frames, none.txt, and state `-`; source/probe/manifest/IPL/input hashes were rechecked. Boot state SHA-256: `6d12ae8c2df49331fd631c6e55e91448c10a4911ad9175586457090d4dd1dfa4`.

From that checkpoint, original-ROM route steps were:

1. enter: 1200 frames, startskip.txt
2. east: 1800 frames, east.txt
3. gate: 600 frames, gate.txt
4. door: 600 frames, door.txt
5. cross: 600 frames, cross.txt
6. west: 1200 frames, west.txt
7. temple: 1200 frames, temple.txt
8. lowwest: 1200 frames, lowwest.txt
9. highwest: 1200 frames, highwest.txt
10. approach: 300 frames, approach.txt

Every step loaded the immediately preceding ordinary-play continuation. All ten succeeded and ended unpaused in state 10. The resulting approach screenshot shows the player and an enemy in front of the temple at night, with time 0257. The labels temple/templedoor describe the original navigation attempt, not proof of entering or clearing a temple/boss.

The same resulting approach state was loaded into original, same-layout SlowROM control and v0.2, with MEMSEL restored to 0/0/1. This is a controlled common-original-state comparison, not three independently cold-booted complete routes. No game RAM was edited and no synthetic state was used.

All three comparisons ran 600 frames with templedoor.txt: Up at 0–39, Left at 40–119, Up at 120–199, and no input at 200–599. Controller records, exact argv, ROM/input/state SHA-256 values and bounded execution records are included in the ROM-free manifests.

The original's first seven $2131 writes at v32 exactly reproduce the historical source records, including master-cycle values, providing a stronger condition check than scene appearance alone.

## State-separated comparison

Classification below uses **end-of-frame state**, with pause zero throughout. State 13 begins at frame 196 in all three ROMs; that boundary frame can include the last ordinary-state dispatch before the state change.

- State 10, frames 0–195: 196 frames, 135 differing source/v0.2 video frames, 249 changed blocks. Bound x0–31/y78–79.
- State 13 transition/game-over, frames 196–599: 404 frames, 11 differing source/v0.2 video frames, 15 changed blocks. Bound x0–15/y78–79. Last differing video frame is 210.
- Paused frames: zero.

Original/control are equal in **all recorded AV CSV columns**, every block hash, raw low-RAM snapshots, branch trace, and the complete PPU/APU trace including timing.

Original/v0.2 match selected mode/state/pause/counters and all DMA counts/hashes on every frame. Both have 579 normal NMIs, zero busy NMIs, and 197 ordinary-state dispatches by the end. No slowdown benefit is claimed for this window.

Full raw RAM equality is not asserted. Original/v0.2 low-RAM snapshots contain 12,640 differing byte observations across 600 snapshots, including $0094–95, $1E20, $1E28–29 and a subset of $1EC8–$1EFA. Exact addresses are in the JSON; these differing contents were not semantically audited here. The branch trace is identical.

## Exact pixels and rendering-write evidence

Two short replays from the same approach state captured representative end frames. Every AV CSV field in each capture replay equals the corresponding prefix of the 600-frame traced run.

- Frame 6, state 10: exactly **64 output pixels**, inclusive bbox **[0,78,31,79]**. This is the maximum observed four-block width, equivalent to native 16×1. The compared colors cross the same building-background detail.
- Frame 196, state-13 boundary: exactly **32 output pixels**, inclusive bbox **[0,78,15,79]**, equivalent to native 8×1, across bamboo/sky background.

The full trace includes both PPU and APU addresses. Separating them is important:

- Non-APU PPU records: **467,329 in both ROMs**. Recorded frame/address/value/order match exactly; 355,709 have different timing.
- Example at frame 6: $2131 receives $24 at v32/h44 in original and v32/h90 in v0.2. The earlier writes likewise show instruction-boundary phase changes. This supports changed color-math timing as the mechanism; the image comparison itself establishes location and extent.
- Full combined trace counts differ (482,389 versus 482,397), because the APU retry stream differs. It would be incorrect to call the combined trace byte-identical.

No register reordering, raster masking or ROM change was used to obtain these results.

## Audio boundary, without listening claims

CPU-to-APU raw writes number 15,060 original versus 15,068 v0.2. After masking addresses to 16 bits, pairing adjacent $2142/$2143 writes and collapsing consecutive identical operations, both produce **341 operations in the same order**. This reproduces the earlier command-level result; it does not prove identical accepted-write timing or perceptual sound.

Per-video-frame cumulative sample counts differ on 102 frames and PCM hashes on 403. The final cumulative interleaved sample count is equal (958,372, i.e. 479,186 stereo sample pairs); final PCM hashes differ. No audio listening or perceptual equivalence is inferred.

## Runtime and reproduction

All new emulator processes used the existing run_bounded.py: one affinity core, nice +10, 2 GiB address-space limit, and 90-second CPU/wall limits. All succeeded without timeout. CPU overclock, accurate PPU/DSP, seed and observer configuration are unchanged. Probe SHA-256: `e9b8bb2f2665f9be78209da3960faef89e20cccfd43ce9e2091dc356e05df0ae`.

`reproduce_night.py RECOVERY_DIR NEW_OUTPUT_DIR` reproduces from a fresh original cold boot, then the exact route, three 600-frame comparisons and two representative captures. It refuses an existing output directory and checks the three ROM hashes. The new wrapper was syntax-checked, not executed as an additional full replay; exact executed argv and results are independently retained in execution-manifest.json. `controller-inputs.json` contains only button events.

After a reproduction, run `analyze_night.py OUTPUT_DIR`, `capture_pixels.py OUTPUT_DIR`, then `augment_night_results.py OUTPUT_DIR`. The last script uses the preserved historical pixel summary for the exact original timing cross-check. JSON outputs contain no copied game images, audio, RAM or states.

Private visual evidence remains outside the ROM-free package: `frame6-source.ppm`, `frame6-fast.ppm`, `frame196-source.ppm`, `frame196-fast.ppm`, plus labeled `frame6-comparison.png` and `frame196-comparison.png`. No ROM, IPL, screenshots, audio or raw state is to be copied into the repository from this working directory. This night result is separate from the already validated lower-HUD paused-state difference at y394–395.

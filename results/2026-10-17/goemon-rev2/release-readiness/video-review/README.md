# Normal-speed owner visual-review clips

Two silent side-by-side MP4 clips show original (left) and unchanged v0.2 (right), each from the same saved state and controller input. Each panel preserves the full 512x480 emulator output; only a 36-pixel label strip is added above it. There is no frame interpolation, input-phase alignment, speed-up or slow-motion. The first 300 frames are presented once, about 4.992 seconds.

NTSC playback uses the pinned core's colorburst 315/88 MHz times six, divided by the average noninterlaced frame duration 262*1364-2 master clocks (the short line occurs on alternate fields): approximately60.0985fps. This is normal-speed playback rather than the emulator's wall-clock execution speed.

- night: the first300 frames of the earlier600-frame temple/night replay, before its later death/game-over sequence; same approach.state and templedoor.txt.
- pause: the earlier300-frame pause-hold replay, same lake-pausemenu.state and no input. The mostly stationary picture is expected because gameplay is paused.

Only an optional every-frame PPM output call was added to a separately built frontend; the existing probe, core objects and ROM were not overwritten. All four new captures' entire AV CSV files are byte-identical to their corresponding prior recorded runs. observer-equivalence.json records this check. This validates that recording did not alter the measured outputs; no fabricated frames are used.

The browser-compatible MP4 uses H.264 High profile/yuv420p, CRF10. It is not a lossless pixel archive. At representative night frame196 and pause frame1, decoded contrast at the raw differing pixels remains approximately94%/98% of the raw mean absolute channel difference. See encoding-check.json. Static previews were inspected for correct labels/full frames, but no independent normal-speed perceptual pass is claimed. The owner is being asked whether the visible differences are distracting in ordinary viewing.

All PPMs, encoded MP4s and private states stay out of GitHub. This folder contains only source, reproduction commands, hashes/aggregate results and bounded-execution records. Existing raw captures and input-state ancestry are described in night-recheck/ and PAUSE_RASTER_RECHECK.md. Hardware and alternative-emulator viewing are not inferred from these clips.

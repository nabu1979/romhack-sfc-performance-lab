## 2026-10-17: Goemon Rev 2 FastROM v1.0

The unchanged v0.2 ROM is now designated v1.0 after completing the planned sampled checks and owner acceptance of the four audio clips and two normal-speed visual comparisons. See the root README's release documentation link and the release-readiness/GATE_STATUS.md record. Full continuous play, stage 7/8 boss clears, hardware and other emulators remain untested. Earlier progress notes below are historical; v1.0 changes packaging and documentation only, not ROM bytes.

# Goemon Rev 2 v0.2: bounded terrain-lookup extension

> Current status (2026-10-17, later validation): the historical interruption below has been recovered. The v0.2 archives were independently rebuilt/IPS-checked and ZIP-CRC verified; candidate SHA256 remains `5c43f5fd5a11d3610a6a2b251de1537f989f52e379f8a1f2e372b6c35831f069`. Ordinary controller navigation has now cleared the final castle bosses and reached the ending's 「おわり」 picture. See [release readiness](release-readiness/RELEASE_READINESS.md), [acceptance gate](release-readiness/RELEASE_GATE.md), and [reproduction route](release-readiness/final-stage-navigation-route.json) for current results and qualifications. The owner reported no issue in the four presented audio clips; normal-speed raster judgment remains open; no v1.0 declaration is made. The original checkpoint below is retained as history.

2026-10-17. This checkpoint records results actually returned by the tools before an execution transport failure at approximately 04:30 UTC. The v0.2 distribution ZIP is not yet verified or delivered. A 2,100-frame cold-boot run was started, but its completion was not retrieved. Existing v0.1 files and results remain at commit 34ef24cf452ffc43a43481d328a082c132a31490.

## Additional change and measured benefit

On top of v0.1, change ROM offset 0x2F4FE from 05 to 85: JSL $05:F500 becomes JSL $85:F500. Recompute the SNES checksum. The source and output hashes are in v02-observed-results.json. A newly built output reproduced the tested candidate hash, and the three builder unit tests passed. The IPS was generated and its hash recorded; independent IPS reconstruction and final archive checks still need completion for v0.2.

The exact 65-frame valley test now performs 64 gameplay dispatches with one busy NMI, compared with v0.1's 63/two and original's 62/three. At 300 frames the result is 299 dispatches/one busy, versus original 297/three. Same-layout SlowROM control remains 62/three and matches original video/audio/DMA/game counters. A second 100-frame heavy case remains 97/three.

F500–F549 is a 74-byte straight-line lookup with no branches, calls, PHK, DBR changes, stack inspection or I/O. It reads DP, inherited-DBR data and fixed bank 7F WRAM, and writes only DP temporaries. The caller's preceding multiply I/O and delay remain untouched. Only this one call is changed; direct calls to the F530 suffix and copy routines F54A/F5A9 remain unchanged.

## NMI timing interpretation

At frame 38 the previous NMI has cleared its busy flag and reached register restoration. A new normal NMI executes before the old RTI. Frame 37's 632,042 clocks therefore includes the nested frame-38 NMI's 274,482 clocks. Do not present it as one update's isolated cost or as a two-frame slowdown. Entry stack values 1EF8/1EEE and the old frame-ending PC 8181 (PLY) agree with safe nesting during the existing PLB/PLD/PLY/PLX/PLA/RTI epilogue. The new normal dispatch is real, and observer-off video/audio/game-counter results match over 300 frames.

## Regression checks returned successfully

- Two-player movement/jump/attack: 2,400 frames; video, DMA and selected gameplay state/counters match original exactly. Audio hashes differ in 2,249 frames, as in the previous candidate's timing-sensitive test.
- Pause/resume: 300 frames, identical pause and game counters, with 135 frames having the pause flag set. Video differs on 40 frames, confined by block hashes to output x0–15, y394–395 (512x480 output). The inspected first mismatch has only four changed output pixels, at x4–5/y394–395.
- Game over/restart: game-over state 13 reached in the night test. Repeated normal Start input returns to gameplay state 10; 600 restart frames match original video and game counters. A single early Start press alone did not leave the menu and was not counted as a successful restart test.
- Night scene: 600 frames; DMA and selected state/counters match, with 146 differing video frames confined to x0–31/y78–79. Raw audio is bit-identical to v0.1. The normalized 341-command APU sequence matches original.
- Observer disabled: the v0.2 300-frame heavy test's video/audio/counters match the observed run. Disabled transfer counters are not meaningful for this comparison.

## Visual and audio assessment

Full-size and enlarged still images were inspected. The measured differences are thin left-edge background/UI-border scanlines. No player/enemy obscuration, unreadable gameplay information or large display corruption was observed in these images. This is bounded visual evidence, not whole-game or hardware validation.

The night audio has the same duration (479,186 stereo samples at the core's 48 kHz output), finite values, peak and maximum adjacent-sample step as the original. Its waveform is identical to v0.1, and normalized APU commands match. For 368 non-silent 2,048-sample Hann windows at 1,024-sample hops, magnitude-spectrum cosine similarity has minimum 0.9985387523153069 and median 1.0. These objective tests do not prove perceptual identity. WAV/MP3 comparison files were prepared, but the execution model explicitly reported audio input unsupported; no listening validation is claimed.

Moving the color-math write earlier was considered and rejected: it delays BG3 scroll writes and can transfer the spill into another visible register. IRQ-bank alias alone likewise did not eliminate the spill. Neither change is part of v0.2.

## Scope decision

The remaining heavy NMI is approximately 435,202 clocks. Resolving it would require substantially more changes than this one safe lookup alias. Bank/page profile totals must not be confused with this function's cost: the F500 page includes independent copy loops and calls. The narrowly scoped v0.2 extension yields a second recovered update in the demonstrated case; broad bank conversion is not justified as part of this bounded release.

No ROM, game audio, images, raw RAM or save states are included in this repository checkpoint. ROM-containing ZIP preparation was separately authorized only for local/private delivery, not the repository. The prior v0.1 private playable ZIP was prepared and verified locally; the new v0.2 ZIP remains pending after transport loss.

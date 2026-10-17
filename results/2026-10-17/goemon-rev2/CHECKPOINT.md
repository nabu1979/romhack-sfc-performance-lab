# Goemon Japanese Rev 2: recoverable FastROM research checkpoint
Date: 2026-10-17 UTC. Status: **candidate, not a completed slowdown-improvement release**.

This supersedes the intake's statement that no execution had occurred. Execution subsequently became available, and the work below was performed. At approximately 02:57 UTC the executor connection failed; subsequent parent checks reported the recent working directories absent from the available filesystem snapshot. The uncollected runs and unuploaded local artifacts must not be assumed to have survived. This checkpoint preserves code and findings retained in tool output.

## Preserved patch and exact identities
The source-only builder is [build_patch.py](../../../experiments/goemon-rev2/tools/build_patch.py).
It requires the exact headerless, 1,048,576-byte owner-supplied Japanese Rev 2 ROM:
- Source SHA-256: 9fc2d2da1d1153a7d54db066f81ee43347228458792bd1f042cab065a35c02d8
- FastROM candidate (local name fast2): 372b55a4f84881d085a519a885b0d4c3f7f35ee5273cc6965b9a2534fd111928
- Same-layout slow-access control (control2): c78048376ac0d17e2ef103a954fce0e9c33cd295f6138a2054391ba30a6c4e73

The fast candidate changes seven bytes including header/checksum:
1. ROM offset $07E0: STX $0D becomes STY $0D. Static entry analysis establishes D=$4200, X=$00, Y=$01, 8-bit index width. This enables MEMSEL without changing registers, flags, instruction length or instruction timing.
2. Offset $0162: the OAM JSL target bank changes $00 to $80, calling the existing $9444 code through the FastROM mirror.
3. Header map byte becomes $30, and checksum/complement are recomputed. Verified candidate checksum/complement: $0808/$F7F7.
The slow control has the same bank mapping and header but retains MEMSEL=0. No SA-1 conversion, gameplay/content change, or wholesale code relocation is included.

The isolated wrapper experiment called fast3 enabled FastROM only during OAM. Its 37-byte wrapper did not eliminate all image-hash differences and was not selected. The first candidate's initialization was cleared later during boot and was rejected. Neither is a release.

## Established local performance result
Four identical-input OAM captures, each executed on source/control2/fast2:
| Slow-access master clocks | Fast candidate master clocks | Reduction |
| ---: | ---: | ---: |
| 44,708 | 40,628 | 9.13% |
| 51,440 | 46,296 | 10.00% |
| 53,276 | 48,018 | 9.87% |
| 55,116 | 49,140 | 10.84% |

Input WRAM, all 544 OAM output bytes and return registers matched. Source and slow-control output WRAM matched. Fast output differed only in consumed stack space below returned S: six bytes in one capture, one byte in another. An independent static audit found no concrete bank-semantics defect: same-bank JSR/JMP remain valid, DBR is explicitly set to $7E, fixed-bank long reads are unchanged, and the intentional RTL into generated WRAM code returns correctly.

**These are OAM routine costs, not game FPS or demonstrated reduction in visible slowdown.** Heavy-load improvement has not been established.

## Gameplay and observations actually collected
- 1,200-frame cold boot and a further 1,200-frame start sequence completed for source, slow control and fast2. Fast2's actual MEMSEL=1 was observed.
- All 1,200 start-sequence video hashes and $003A/$0032/$0070 values matched. Boot had one video-hash mismatch; it was not fully investigated.
- A same-state 1,500-frame town/dialog/movement/jump sequence completed on source and fast2. DMA events/data hashes and those RAM markers matched; video hashes differed in 795 frames.
- A naturally reached outdoor combat sequence, 600 frames with movement/attack/jump, completed on source and fast2. DMA and RAM markers matched; video hashes differed in 301 frames.
- Start-button pause/resume input scripts completed for 300 frames on source and fast2. This alone is **not proof that pause actually activated**; the pause flag and simulation freeze were not established.
- A 1,200-frame no-input death experiment completed on source. A later matched fast2 death run and two 372-frame image-difference runs were launched, but their completion/results could not be retrieved after the connection failure. No death/revival pass is claimed.
- $003A increments even during the intended pause interval. Its exact semantics remain unverified; it must not be labeled a simulation-update count. Likewise $0070 is an engine-state marker, not established as the gameplay level number.
- Audio hashes and some sample scheduling differed. No complete audio-equivalence or listening check was performed.

## Image differences: substantial diagnosis, unresolved final boundary
In sampled town screenshots, differences were 32 output pixels: x=0..15, y=78..79 in a 512x480 image (8 SNES pixels on one scanline). Other sampled screenshots matched.

A targeted ten-frame trace (frames 295..304) compared 17,174 PPU writes: the frame/address/value sequence matched exactly. The original IRQ color-math write to $2131 occurred at scanline 32, horizontal master-clock positions 42..90; fast2 had the **same range**, with different per-frame timing. This supports a changed phase of existing raster-boundary jitter, not a demonstrated new broad rendering corruption.

However, a more restrictive all-frame check on a 600-frame rerun found:
- Full video hash mismatch: 257 frames.
- Hash after excluding only x<16, y=78..79: 10 frames still differed.
- Residual frames: 371, 375, 446, 450, 454, 510, 512, 562, 566, 580.

Those ten frames were still under investigation. The first residual frame was being regenerated for exact pixel comparison when execution was lost. Do not claim all differences are confined to the sampled 32 pixels. Do not broaden an exclusion region merely to obtain a passing test.

## Verification and source retention
Before the outage, the preserved builder passed three Python unit tests (wrong-source rejection, checksum validity, checksum idempotence). It rebuilt fast2 from the private source, produced the expected SHA-256, and binary comparison with the measured candidate passed.

Measurement used pinned official bsnes 78474e5d39f58872dc21aca18cf9eb583b147fe7, accurate PPU/DSP, CPU overclock 100%, deterministic entropy, and research observers based on the existing repository foundation. Runs were restricted to one CPU core, nice 10, 2 GiB address space, and 90 seconds wall/CPU per process; runtime network was unused.

A consolidated 230-line observer patch and 561-file source identity manifest were generated locally and checked against official Git blob identities. Their complete content was **not retrieved or uploaded before the outage**. They are not part of this checkpoint and their recoverability is unconfirmed. The full emulator build was not clean-room rebuilt. Raw traces, states, screenshots and runtime binaries also remain unverified after the snapshot change.

## Recovery and completion gates
1. Materialize the owner-authorized source again through its supported file source; verify its exact hash.
2. Run the preserved builder to regenerate fast2 and slow control; verify the two expected hashes.
3. Reconstruct the observer frontend from the repository's pinned bsnes/normal-play measurement foundation. Confirm callback/observer-on-off neutrality and keep private ROM/state data out of GitHub.
4. Establish an actual simulation/update marker and pause flag from code, then obtain a real heavy-load comparison.
5. Recollect the residual image frames, audit the full differing region and register timing, and distinguish original raster jitter from new regression.
6. Verify pause, death/revival, audio behavior, and final-ROM cold-boot execution. Only then decide whether to release a playable experimental build with accurately bounded claims.

No distribution ZIP was completed or uploaded in this attempt. No ROM, state, raw trace, or screenshot is stored in this repository. Existing Gradius III and Chou Makai-Mura releases are unchanged.

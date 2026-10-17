# Goemon Rev 2 FastROM v0.2: additional release-readiness checks

2026-10-17. The final candidate is unchanged: SHA-256 `5c43f5fd5a11d3610a6a2b251de1537f989f52e379f8a1f2e372b6c35831f069`. This is a continuing validation checkpoint, not v1.0 or a complete-game pass.

## Reconstructed toolchain and artifacts

The official bsnes `78474e5d39f58872dc21aca18cf9eb583b147fe7` source and the existing ten-file observer patch were reconstructed. All 551 unchanged source files match the earlier pinned manifest; the build verifies every modified file against observer-provenance.json. A fresh build of all 34 translation units plus linking completed, unlike the earlier mixed-object build. Executable SHA-256: `e9b8bb2f2665f9be78209da3960faef89e20cccfd43ce9e2091dc356e05df0ae`. CPU overclock remains 100%; accurate PPU/DSP, no hotfixes, deterministic seed. Each process is restricted to one core, 2 GiB address space, 90 seconds and nice +10.

The 64-byte private IPL was reconstructed from the official snes9xgit/snes9x `apu/bapu/smp/iplrom.cpp`, Git blob `a2ade89d948e91ac13ad2bce9e9c1e57ea7b0fe5`; SHA-256 `c95f88b299030d5afa55b1031e2b5ef2dff650c4b4e6bb6f8b1359436521278f`. No IPL or commercial ROM is added here.

All three builder unit tests passed again. Rebuilding from the exact supplied original and independently applying the IPS both reproduced the final ROM. Exactly eight bytes differ from the source, including four checksum bytes. Both delivered ZIPs passed CRC checks and retained their previously reported sizes/hashes. See artifact-recheck.json.

## Late-stage entry and sampled regression

The normal 31-kana diary UI accepted the published passwords for stage 7 (Izumo), 8 (Ryukyu), and 9 (dungeon). Actual output images were inspected. This uses a common original diary-menu continuation with candidate MEMSEL restored to 1. It is not a test of clearing the preceding boss or of a continuous entire-game playthrough. Password source: https://120en.net/yukihimememo.html . These passwords include their author's recorded money/items.

From each candidate-generated ordinary-play continuation, comparisons load the same state in original, same-layout SlowROM control and final candidate, restoring MEMSEL to 0/0/1 respectively. This is a controlled shared-state test, not independent cold-boot route equivalence.

- Stage 8 stationary town, 600 frames: original/control match all recorded comparison fields. Final candidate matches every video hash, DMA hash/count, selected game-state field, and 600 gameplay dispatches with zero busy NMIs. CPU-to-APU write values/order match (15 writes, 12 normalized operations). PCM hash/sample-count timing differs; the final PCM hash differs. This does not close listening validation.
- Stage 9 stationary dungeon, 600 frames: the same video/DMA/state/gameplay comparisons pass. The three intermediate cumulative PCM mismatches coincide with sample-count boundaries; final cumulative PCM hash and sample count match (958,422 interleaved samples). No new APU writes occurred in this window, so zero-versus-zero command counts are not a command-coverage claim.
- Stage 7: ordinary controller movement reached the torii and transitioned from town into Ryujin Pond's action scene. Further normal movement, jump, attack, flight and boat attempts ran, including death/revival. Boss arrival/defeat remains unverified.

## Additional operation checks after reconnection

Three additional common-state comparisons each ran 1,200 frames with movement and repeated attack: stage 8 town (down then right), stage 9 dungeon rightward, and stage 9 dungeon leftward with repeated jumps and attacks near regular enemies. Original/control match all comparison fields in all three. Candidate video, DMA, selected state, and gameplay-update fields match on every frame; each has 1,200 gameplay dispatches and zero busy NMIs. These routes end against boundaries within their current scene, so they do not validate a boss or clear transition. Stage 8 screenshots and money counter show an ordinary enemy encounter; stage 9 combat includes armed regular enemies.

CPU-to-APU write value/order sequences match: stage 8 has 60 writes (21 normalized operations), stage 9 rightward has 50 writes (one repeated normalized operation), and stage 9 combat has 81 writes (65 normalized operations). Cumulative PCM differences remain; actual listening is still unperformed. Detailed JSON files use the `stage8-action`, `stage9-action`, and `stage9-combat` prefixes.

The normal stage-nine lower-to-middle corridor transition was separately compared for 300 frames. Every comparison field, including video/DMA/state/PCM, matches between original and candidate; original/control also match. Both end at 154 gameplay dispatches and 42 busy NMIs. These counts include a scene transition and are not a performance-improvement claim. See `stage9-floorchange-*.json`.

A further normal route reached the lord in the upper prison corridor. A shared-state 900-frame conversation replay has matching candidate video/DMA/selected-state fields and matching 94 APU write values/order; original/control match all comparison fields. PCM timing differs. This verifies sampled NPC text progression, not a boss event. Navigation used the publicly available dungeon guide at https://i-njoy.net/gg1_m09.html; its image is not included here.

Normal shop entry and menu selection also executed, but these navigation attempts are not a three-ROM paired pass. The stage 7 pond flight attempt expired and the player died; no boss was reached.

## Stage 7's 2,400-frame paired route: important qualification

Original and same-layout control match every compared AV/DMA/state field. Low RAM, APU-write trace, branch trace and NMI timing trace are also byte-identical for this run. This is strong control evidence for these conditions.

The final candidate's first video difference is frame 597 during scene-load state 9. Both runs still have gameplay dispatch count 439. Original's frame-596 NMI crosses into frame 597 (363,834 master clocks); candidate finishes within frame 596 (356,744). Original then takes the busy branch with $003C=1, while candidate takes normal/state dispatch. This is real transition workload crossing a frame boundary, not the explicit $003C=$80 wait, and not an active-gameplay slowdown measurement.

Candidate reaches state 10 at frame 609 rather than 610. Once event timing differs, repeated jump/attack edges tied to output-frame numbers no longer describe identical logical gameplay conditions. Simple one-frame video alignment already fails at frame 612. State-22 entry later occurs at candidate 1300 versus original 1376. Therefore the ending busy counts (198 versus 202) must not be reported as four equivalent gameplay stalls eliminated. All recorded busy branches are in states 7/8/9/17/22; none are in ordinary gameplay state 10.

Normalized APU operation contents agree through indices 0–102. The first operation frame change is index 88 ($2140=$20 at original 791 versus candidate 790). The first differing operation value is index 103, candidate $2140=$3E at 949 versus original's next $2140=$0C at 952. This follows the gameplay divergence, but the traces do not identify every sound event or prove all differences harmless. Cumulative PCM differences first appear at frame 274; this is not evidence of an APU command-content mismatch there. This paired route is not a full regression pass or an audio-equivalence result.

## Cold-start wording correction

A new 2,100-frame *no-input* final-ROM cold boot completed. Comparing its first 1,200 frames with a new 1,200-frame no-input original boot gives matching mode/state/frame counters and one video mismatch at frame 1009, plus audio/DMA timing differences. The earlier reports also recorded one no-input boot video mismatch. The historical claim of 1,200-frame exact video equality concerned the later Start-input sequence, not no-input cold boot. Do not conflate those conditions. This new no-input run does not retrospectively validate the previous interrupted `coldplay2100` run.

## Prison escape transition and APU qualification

Normal controller play completed the lord conversation, returned to the starting prison cell and broke the hidden wall. The resulting 600-frame escape replay matches original/control in all recorded comparison fields and final state bytes. Candidate timing diverges during scene loading: the frame-219 NMI finishes at source frame 222 versus candidate 221 (1,077,658 versus 1,070,464 clocks). Candidate reaches state 10 at 263 versus source 264; 32 shifted transition images match exactly. Busy counts 74/73 belong to loading states, not active gameplay. Both finish in mode 6/state 10/scene kind 3. Subsequent exact video equality is not claimed.

APU upload write-sequence differences occur earlier, at frames 117–149, so they cannot be explained solely by the later input-phase shift. Seven isolated normalized $2142/$2143 insertions/deletions occur; $2140/$2141 value sequences match and the subsequent 2,201 normalized operations match. The CPU-side observer does not record acknowledgement reads or SPC-side acceptance, so identical accepted transfer histories are unproven.

A serializer-layout-checked final-state audit finds only 25 differing APURAM bytes, all at $0010–$035C; $035D–$FFFF matches exactly. This supports preservation of final upper-memory content, but the low-byte roles are unclassified and 13 DSP registers differ. It is not a perceptual audio pass or proof that every difference is harmless. See STAGE9_ESCAPE_AUDIT.md and its reproducible ROM-free audit scripts/results. No ROM-code fix is justified by these observations alone.

## Fresh held-pause raster assessment

The original, SlowROM control and candidate were re-run for 300 no-input frames from the same controller-generated paused Ryujin Pond state. Original/control match all AV, raw low-RAM and branch records. Candidate differs in video on 110 frames; all changed blocks are inside output x0–15,y394–395, the far-left decorative trim of the bottom HUD. A replayed actual-pixel sample at frame 1 differs in only 16 output pixels (native 4 pixels × one scanline), gray versus white. No text, number, actor or terrain is covered. The full observed bound contains decoration only, so this sampled pause difference is cosmetic rather than missing required game information. Normal-speed flicker visibility is not established by stills.

Recorded PPU write frame/address/value/order match across all 222,300 entries, with changed write timing consistent with the color-math boundary. Selected game-state, DMA and PCM fields match, but raw RAM differs at $0094–95 and some CPU-stack bytes; their full equivalence is not claimed. This new lower-HUD pause check is separate from the historical upper-edge night difference at output x0–31,y78–79, whose raw evidence has now been recollected below. See PAUSE_RASTER_RECHECK.md and pause-raster-results.json.

## Reconstructed night raster assessment

The preserved normal-controller route was replayed from a verified original cold-boot checkpoint, then a shared-original-state 600-frame source/control/candidate comparison. Source/control match all recorded AV, raw RAM, branch and PPU/APU timing records. Candidate reproduces exactly the historical 146 differing video frames / 264 blocks, all within output x0–31, y78–79. State 10 accounts for 135 differing frames out of 196; the state-13 transition accounts for 11 out of 404. None are paused. Actual-pixel samples show only the temple/bamboo decorative upper background color boundary, without required HUD, actor or walking-ground overlap. Still inspection supports a cosmetic classification for these samples; normal-speed flicker visibility remains unjudged.

All 467,329 non-APU PPU records match frame/address/value/order, with timing changes. Normalized APU operations match all 341 values/order, while PCM timing/hash and some raw RAM bytes differ. This is not an audio listening pass or full-state identity. The complete ROM-free route, bounded-run records, reproduction and analysis scripts are in night-recheck/NIGHT_RASTER_RECHECK.md. No ROM changes were made.

## Rooftop approach: first divergence traced to original PRNG

A new shared-state 500-frame gunman/movement/jump/attack window has exact original/control AV equality, but candidate DMA hash diverges at f52 and video at f54. All selected logical counters remain equal: 500 ordinary gameplay updates, zero busy NMIs, mode 6/state 10. These differences are retained, not masked or labelled a regression pass.

The first object-state difference is f41 at $0A48–49, source $FFE0 and candidate $0120. A 43-frame instruction-observation replay exactly reproduces the original run's lowRAM and all AV columns. It shows the existing code loading $0094 and using its low bit to select the opposite off-screen spawn coordinates (-32 or 288), then copying that parameter via $0018 to object base $0A40 + $08. The main idle loop repeatedly adds $003A into $0094; identical logical-update counts do not synchronize this timing-dependent PRNG. Relevant code ranges are byte-identical in all three ROMs. Before f41, all lowRAM outside $0094–95 and $1E00–1FFF matches. OAM begins diverging at f51; normalized APU contents/times match the first 17 operations through f340, then later sound events differ.

This establishes the first enemy-placement difference as an existing speed-sensitive random selection, rather than a corrupt initial transfer or missed update. Later enemy positions and player damage differ materially, so this is not a same-event comparison after f41 and does not prove all subsequent differences harmless. Full evidence and reproducible diagnostic scripts are in approach-rng-audit/. No ROM change was made or justified by this first-divergence diagnosis.

## Further normal navigation and private listening material

Normal controller navigation subsequently climbed both ladders above the final-stage town, broke the upper pot, defeated its guard, collected the recovery item, and reached the moving cloud platforms. Failed jumps and deaths remain in the execution records. These are navigation coverage, not a boss-entry or paired-regression pass; the final castle and bosses were still unverified at that checkpoint. Subsequent coverage is documented below.

Four private comparison WAVs were prepared: source/candidate for a lake pause/BGM window and the prison escape transition, each 300 frames (about five seconds). They use matched state/input and MEMSEL 0/1; raw output is float64 stereo resampled by the existing frontend to 48 kHz, converted to PCM16 without level normalization or time alignment. WAV readback and AV sample counts were checked. Only reproduction scripts, hashes and metadata are saved under audio-review/. WAV/PCM stays private. No listening was performed; waveform metadata is not perceptual validation.

## Final castle and lantern boss: extended coverage

Ordinary controller navigation reached the final castle, defeated both door guards, entered the hall, collected its checkpoint, and entered the lantern boss. Shared-state original/control/candidate comparisons cover the guard fight (100 frames), castle entry (240), and boss entry (180): video, DMA and selected game-state fields match throughout. Original/control match every recorded AV field. Guard/castle-entry APU value sequences also match; PCM timing differs.

The boss-entry transfer normalizes to 933/932 operations, a net count difference of one rather than a single differing operation. There are 11 edit regions at frames 60–77, all $2142/$2143 pairs. $2140/$2141 value sequences and the final 832 normalized operations match. Final APURAM is byte-identical over the entire 64 KiB and all 128 DSP registers match. This is strong final-checkpoint evidence; accepted-transfer history and perceptual audio equality are not established. See lantern-apu-audit/.

A 600-frame upper-platform boss-combat comparison has original/control equality. Candidate video first differs at frame 137, simultaneously with the original's one busy NMI: original 599 updates/1 busy, candidate 600/0. Raw APU values/order (39 writes) and normalized operations (25) match. This is a scoped busy-NMI reduction, not a full same-frame regression pass; later frames do not all match under a simple one-frame shift. A read-only audit further confirms object/OAM equality through frame 136 and lowRAM equality outside the PRNG/stack through frame 135. The original frame-136 NMI spans 367,218 clocks and crosses into frame 137; the candidate completes in 344,314 clocks within frame 136. This directly supports a normal-play overrun reduction, rather than a preceding random enemy-placement divergence. See bossupper-overrun-audit/. The candidate subsequently cleared the white-lantern wave and reached the red-lantern wave through ordinary controller inputs. Boss defeat and subsequent transitions remain open unless a later section records them.

## Lantern defeat and next-boss transition

The candidate defeated the lantern boss through ordinary inputs and automatically entered the Otafuku Mask fight. A shared-state 600-frame red-lantern combat window matches original/control/candidate video, DMA and selected game-state fields throughout; all 26 raw APU writes and 8 normalized operations have identical values/order. PCM timing differs.

A separate 1,200-frame lantern-final-phase / defeat / next-boss-entry comparison completes in all three ROMs. Original/control match all AV fields. Original/candidate have identical values/order for all 304 raw APU writes and 205 normalized operations. Video/DMA hash first differ at frame 539: the preceding frame creates effect object $01EC with X=133 versus 197 and corresponding OAM X=125 versus 189. Before that, lowRAM matches outside the PRNG/stack. The existing generator uses $0094 & 7 and the observed seeds select (-32,-32) versus (+32,-32) offsets from common X=165. Code and table bytes match all three ROMs. This static correspondence supports an original random explosion-particle placement difference; a dynamic instruction trace of this branch was not obtained. Matched 540-frame replays reproduce every original AV and lowRAM prefix byte; images show zero boss HP, red defeat flashing and a white explosion particle at the differing coordinates. See defeat-effect-audit/.

Later, the next-scene load yields a separate one-update phase difference at frame 937; the candidate resumes state 10 at frame 957 versus original frame 958. The whole 1,200-frame run is not classified as frame-identical or fully equivalent. The subsequent Otafuku Mask and final boss fights remain open at this checkpoint. The candidate ROM remains unchanged.

## Otafuku Mask defeated; final-boss entry reached

The candidate has now defeated all four Otafuku Mask forms by ordinary controller input and automatically entered the final Hannya fight (stage9-finalbossarrival). This advances the previous checkpoint; the final boss and ending are still unverified. Failed attempts and game-over states remain in the execution records. The successful route is saved in final-stage-navigation-route.json.

A 1,200-frame matched-start first/second-form combat window has original/control equality. Original/candidate video, DMA and selected update fields first differ at frame 304. The original frame-303 NMI crosses into frame 304 with 374,726 clocks; the candidate completes within frame 303 in 356,832 clocks. Main object RAM $0320–1BFF matches through frame 303, supporting a normal-play overrun reduction rather than preceding enemy-randomness divergence. Lower scratch/temporary sound data has earlier timing differences, so full RAM equality is not claimed.

The first 32 normalized APU operations match including frame timing. The next identical $81 command is issued at original frame 149 versus candidate 148. The first value-order divergence is later, at operation 62: candidate frame-475 $06 versus original frame-477 $0E, after update/gameplay separation. Original later reaches state 24 at frame 1189 while the candidate remains in gameplay. This is not a same-event comparison after separation and does not establish harmlessness of every later sound difference. See otafuku-overrun-audit/. Additional late-form/defeat checks are in progress.

## Additional late-boss windows and final-boss progress

A shared-state 900-frame Otafuku fourth-form window has original/control AV equality. Main object RAM matches through frame 104; the original frame-104 NMI crosses into frame 105 (370,344 clocks), whereas the candidate completes in frame 104 (355,386 clocks). The first video/DMA/update difference is frame 105. APU time and later value-order differences occur after this separation. Candidate enters defeat transition at frame 878; original is still in gameplay at frame 899, not in a recorded death state. Continuing the original for 300 controller frames and 120 no-input frames also reaches the final boss. This supports ordinary completion in both versions, not same-event/frame identity. See otafuku-late-overrun-audit/.

The candidate has defeated the final boss's lion phase by reflecting arrows using ordinary coin attacks and reached the Hannya-only second phase. A 600-frame matched-state arrow fight has original/control AV equality; main object RAM matches through frame 130. The original NMI130 crosses into frame 131 (366,580 clocks), while candidate completes within frame 130 (351,752 clocks). First video/DMA/update difference is frame 131; APU value/timing differences are later. Early OAM/scratch intermediate differences are recorded, so full RAM equivalence is not asserted. See finalarrow-overrun-audit/. Final second-phase defeat and ending remain open.

## Release status and outstanding checks

The user's goal is preserved original content and ordinary playable quality; removing every slowdown is not required. Existing stage-six measured improvement remains valid within its stated scope. The stationary and short action stage-eight/nine windows match video/DMA/selected state; the longer escape route has the documented timing and APU qualifications above. No ROM code changes were justified by this checkpoint.

v1.0 is not declared: coverage beyond the recorded lantern-boss defeat/next-boss transition, the final sequence, and actual audio listening are still open. The previously bounded one-scanline left-edge raster difference remains documented; these new video-identical windows neither extend it nor prove whole-game absence. Actual audio listening is unsupported in this execution path and was not performed. Hardware and other-emulator tests remain unperformed. See RELEASE_GATE.md for explicit acceptance criteria.

Raw game states, RAM, audio and screenshots stay private. The source/input/resource manifests and aggregate results here are ROM-free. A transient execution-server disconnect occurred after these results were collected; reconnection confirmed the files remained present. Preservation of this checkpoint is not completion of the outstanding validation.

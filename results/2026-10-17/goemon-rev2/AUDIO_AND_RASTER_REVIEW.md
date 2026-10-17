# Audio/raster diagnostics and next validation target

## Audio, 600-frame night-to-game-over case
Both builds produced 479186 stereo samples. All values were finite; peak magnitude was identical (0.606254524109122). RMS was 0.0783761322265026 original versus 0.07836872271912466 fast2. This small level difference does not prove perceptual equivalence.
67308 stereo samples differed, first index 157968 and last 369540. Difference RMS was 0.008370321357963345, peak absolute difference 0.2582040285643582. Do not confuse difference-signal RMS with the difference between the two overall signal RMS values.
CPU-to-APU writes numbered 15060 versus 15068. Combining adjacent $2142/$2143 writes into pairs and collapsing consecutive repeated operations yielded 341 operations in each stream, with identical ordered contents. The raw retry streams are not identical. This normalization supports preserved command/payload order, not identical accepted-write timing or listening quality.
Some 4096-sample-window differences were reduced by shifts of 1–3 samples. This is consistent with timing changes but is not a blanket equivalence proof.
For each ROM, disabling all instruction/DMA observers reproduced every video hash, audio sample count, cumulative audio hash, mode/state/pause field in the corresponding observed 600-frame run. Observers did not cause the measured differences.

## Separate IRQ-alias experiment, not selected for distribution
Starting with fast2, ROM offset $0199 changed JSL $008EF8 to $808EF8, with checksum recomputed.
Experimental SHA256: 60580869562ee45f3cad311305067c8076f61172e7331d65090790f3b69c61e2.
Static review found no PBR-dependent data/reference or return-address hazard on the observed handler paths. Both IRQ branches change speed, so this is not a pixel-preserving substitution.
Across the same 600 frames, $2131 moved from the next-line late write toward v31 h1350..1362 / v32 h0..28. It did not prove all writes occur inside HBlank. Original-versus-experiment video mismatch count was 107, still confined to x0..31/y78..79 in this case.
Therefore IRQ alias alone is not adopted as a proven raster fix. Removing the handler's redundant inner PHD/PLD was statically reviewed but not implemented: the first lies before the HBlank wait and the second after PPU writes, so their removal does not reliably shorten the critical post-wait write sequence.
Local MEMSEL gating around OAM had also failed to eliminate phase changes in an earlier experiment. Saving CPU time changes interrupt/audio timing even if ordinary low-bank code stays at SlowROM speed.

## Next effect measurement
The user's current assessment is that stage 1 has no relevant slowdown scenes. Stop treating initial-town stress as the main effect test. The 2400-frame two-player result remains bounded regression coverage, not a guarantee for every stage-1 situation.
An additional 3600-frame two-player town attempt also completed 3600 updates and zero busy NMIs; no slowdown effect was demonstrated.
A late-game candidate is stage 6 boss Tsuzura Sukeroku. A speedrunner describes 40–50-frame invulnerability measurements as unstable, probably due to slowdown. This is the author's hypothesis, not a confirmed Rev2-specific benchmark:
https://hanage.kuma.tokyo/rta/yukihime/
Version comparison says VC is version1.2 and has fewer town enemies than the early ROM; early-version town accounts cannot establish Rev2 behavior:
https://hanage.kuma.tokyo/blg.php?aid=57
A game-standard 31-kana stage-6 diary password, recorded in Wii U VC, is being entered through the original Rev2 UI. It includes the pass needed for the mountain. Compatibility and boss arrival are not yet verified:
https://120en.net/yukihimememo.html
Route sources: https://i-njoy.net/gg1_m06.html and https://i-njoy.net/gg1_d06.html
No ROM/state injection is used for diary entry.

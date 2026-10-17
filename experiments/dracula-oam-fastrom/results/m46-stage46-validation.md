# Stage 4 / 6 ordinary-controller validation

Scope: private Japanese SFC original/control/FastROM v0.1. All progress used ordinary controller inputs, accepted SIMON passwords, natural deaths and saved-state retries. No RAM/HP edits, warp injection or ROM changes. Shared-state comparisons are finite tests, not independent cold-boot runs. ROM, states and screenshots remain private.

## Completed coverage

- Stage 4: moving platforms; room 19/20 traversal; huge head reached with HP1, then ordinary-death restart routes improved to HP9 and HP14 with normal whip/item collection. Boss defeat itself was completed by h4 worker.
- Stage 4-2: ordinary transition after boss, stairs, jumping whip ring capture, first Mode7 rotation, full 90-degree rotation, release onto small platform, Medusa-head encounter and ring recapture.
- Stage 6: ordinary stage-entry traversal and representative chandelier boarding/crossing/disembarking; see m46b-chandelier-validation.md.

## Main finite comparisons

| Sample | Frames | Video differences control / fast | OAM differences control / fast | Original / fast OAM clocks | Normal / busy |
|---|---:|---:|---:|---:|---|
| m46-moving-platforms | 240 | 0 / 0 | 0 / 0 | 14,478,118 / 12,501,346 | 240 / 0 (same all builds) |
| m46-statue-hall | 600 | 474 / 474 | 478 / 478 | 53,994,966 / 46,495,338 | 600 / 0 (same all builds) |
| m46-head-appearance | 220 | 0 / 86 | 0 / 79 | 10,051,024 / 8,631,054 | 220 / 0 (same all builds) |
| m46-rotation-first | 400 | 0 / 0 | 0 / 0 | 17,432,548 / 14,943,904 | 399 / 1 (same all builds) |
| m46-rotation-late | 880 | 34 / 103 | 35 / 104 | 42,158,300 / 36,271,274 | 880 / 0 (same all builds) |
| m46b-chandelier-cross | 740 | 0 / 0 | 0 / 0 | 39,159,298 / 33,562,114 | 740 / 0 (same all builds) |

First rotation 400f: video, OAM and recorded APU command columns equal across all builds. OAM routine clocks reduced about 14.28%; the one busy NMI is present in all three builds. No overall FPS or busy-reduction claim.

Later rotation 880f: all builds end at room21 x407 y237 HP16. Screens show the same rotated room/platform and different Medusa positions / one enemy defeated in fast. Control also diverges. This is consistent with the independently diagnosed idle-loop RNG timing sensitivity; this sample does not independently trace each RNG branch. APU recorded columns: original/control 19 writes equal; fast 20 and unequal. This report does not claim audio equivalence from those counts.

Moving-platform comparison predates expanded APU tracing (0 recorded writes), so its APU equality field alone is not an audio validation. Statue-hall divergence begins with RNG and enemy-object differences; see m46-statue-first-divergence.json and parent RNG timing analysis. Head appearance differences are recorded, not treated as corruption merely because timestamps differ.

## Reproducible natural-state/input chains

- results/m46-stage4-head-route-catalog.json: initial head appearance.
- results/m46-stage4-hp9-route-catalog.json: HP9 short-chain head entry, used by h4 boss defeat.
- results/m46-stage4-hp14-route-catalog.json: HP14 short-chain head entry via normal meat pickup; preserved as a fallback.
- results/m46-rotation-route-catalog.json: boss continuation through first rotation, normal death and HP16 stage4-2 restart, platform landing and ring recapture.
- results/m46b-chandelier-route-catalog.json: 28 segments / 5942 frames to chandelier crossing.

Key private states: m46-stage4-head14 (HP14); m46-stage4-rotationstairs (before ring capture); m46-stage4-ringgrab (during first rotation); m46-stage4-rotationfresh (same sequence after natural HP16 restart); m46-rotation-late-{original,control,fast} (all HP16 on rotated platform); m46-stage4-rotationregrab (recaptured ring, then enemy hit, HP15 alive on platform). Each segment input is stored under tools/<name>.inputs.txt and execution metadata under results/<name>-run.json.

## Observed ordinary failure / stopping point

Holding the ring through the Medusa wave at HP1 caused death; the game normally restarted at stage4-2 entrance with HP16 (m46-stage4-ringhold2). After HP16 restart, first rotation and platform landing worked. Ring recapture also worked, but a later Medusa hit and fall caused another ordinary death (m46-stage4-rotationsecond). Per parent scope, exploration stops here. The second rotation, stage4-2 exit, later stage4 boss, stage6 collapsing section and stage6 boss are not validated by this worker.

## Item-route finding

Room20 first green rotating platform has a candle containing small meat. m46-stage4-meatbreak then m46-stage4-meatbounce collects it normally, observed HP9→14. Short-chain upgrade was normally collected after the first sword knight. Long-chain upgrade was investigated but not obtained; no RAM values were modified.

Do not publish private ROMs, states, RAM dumps, screenshots or this full private-input collection to a public repository without separate approval. Parent remains the sole GitHub writer.

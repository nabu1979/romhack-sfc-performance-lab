# Dracula v0.1 — expanded representative validation

2026-10-17. **The bounded representative validation is complete.** The owner requested broader, Goemon-equivalent checks after receiving the early playable version. The ROM remains exactly the same 25-byte-change v0.1; this work expands evidence, not the ROM's changes.

## Scope and method

Three builds: unmodified Japanese Rev0, same-layout MEMSEL=0 slow control, and FastROM v0.1. Ordinary controller inputs and normal NAME SIMON passwords generate the private states. No cheat, warp, RAM/state editing or foreign ROM is used. Tests resume selected naturally reached states in all three builds with MEMSEL explicitly 0/0/1. This is representative segment verification, **not three independent uninterrupted full-game playthroughs**.

Pinned accurate bsnes core: `78474e5d39f58872dc21aca18cf9eb583b147fe7`, inherited Goemon observation hooks, no CPU overclock or fast PPU/DSP. Restored source audit checks 561 files (551 upstream-identical, ten intended observer changes). Each invocation is bounded to one CPU, 2 GiB and 90 seconds. A long ED fast run hit the host timeout and was replaced by successful 1200-frame continuations; a host timeout is not presented as a game freeze.

## Representative coverage

| Area | Evidence | Outcome |
|---|---|---|
| Cold boot, title, name and 1-1 basic controls | original v0.1 summary and smoke tests | Three-build video/OAM match; movement, jump, whip, pause/resume work |
| Stage 8 blood floor/combat/scrolling | `late-cmp-8-chain-comparison.json`, 895f | Video/OAM/APU match; normal894/busy1 in every build |
| Stage A gears/vertical movement | `late-cmp-a-chain-comparison.json`, 1270f | Video/OAM/APU match; normal1236/busy12 in every build |
| Stage 6 chandelier boarding, traversal, dismount | `m46b-chandelier-cross-comparison.json`, 740f | Video/OAM match; normal740/busy0; final room/position/HP match |
| Stage 4 moving platforms and giant head | `m46-moving-platforms-comparison.json`; `h4-boss-validation-summary.json` | Ordinary approach/defeat verified. Tight360f window: lethal hit3f/entity removal4f match, final HP1/position match, normalized APU commands/payload match; pixels can differ |
| Stage 4 Mode 7 rotation | `m46-rotation-first-comparison.json`, 400f | Video/OAM/APU match; normal399/busy1 in every build |
| Slogra defeat | `b3-slogra-killshort-comparison.json`, 240f | Video/OAM/APU match; normal240/busy0 |
| Transition to Gaibon | `b3-gaibon-transition-comparison.json`, 300f | Video/OAM/APU match; normal258/busy15 |
| Gaibon fight start | `b3-gaibon-combat-compare-comparison.json`, 360f | Every build survives and damages boss16→14; random patterns and player damage differ |
| Death/revival and GAME OVER/CONTINUE | `late-life-cmp-death-comparison.json`,600f; `late-life-cmp-gameover-continue-comparison.json`,1800f | Video/OAM/progression match; busy27 and54 respectively in all builds |
| Dracula meat recovery | `df-meat-pickup-compare-comparison.json`,65f | HP9→14 on frame42 in all builds; subsequent spawn position differs |
| Dracula lightning cycle | `df-lightning-cycle-compare-comparison.json`,240f | All retain playerHP16 and damage boss704→560; lightning appears/disappears on the same frames with different horizontal positions |
| Last hit and scripted defeat | `df-final-blow-compare-comparison.json`,120f | Video/OAM match; normal120/busy0. Final bat sequence proceeds automatically, not an extra required combat phase |
| Orb collection and ED entry | `df-orb-ending-compare-comparison.json`,1200f | Orb collected39f; ED transition678f in every build. Fast differs later only around Simon's whip tip in this window |
| Staff montage | `df-ending-credits-stitched-comparison.json`,3600f | All progress; random/timing-dependent frame differences. All three continue through the terminal PRESENTED BY KONAMI screen; an additional300f is stable and image-identical |

Nine ordinary passwords reach 4-1,6-1,7-1,8-1,9-1,A-1,B-1,B-3,B-4. Entry screens alone are not counted as gameplay coverage. Failed blank-name password attempts and exploratory deaths are not successful segment results.

The rotation-followup880f also reaches the same room21/x407/y237/HP16 in all builds; Medusa trajectories differ. Normal death and restart at4-2 with HP16, plus ring re-grab, are confirmed.

Ending continuation: from the shared credits checkpoint each build completes15,600f and another300f at the terminal screen. All terminal frames have one identical video hash, normal300/busy0; terminal PPM SHA256 is identical. See `df-ending-continuation.json`. This validates the finite ending sequence, not an uninterrupted whole-game playthrough.

## Measured performance, without overclaiming

Equal-output samples reduce **OAM preparation routine master clocks by about 14%**, not total game time. Examples: stage-A chain 64,685,978→55,483,732; chandelier740f 39,159,298→33,562,114; Mode7 400f 17,432,548→14,943,904. These matching gameplay samples do not reduce busy-NMI counts.

Two unequal-output windows show fewer busy NMIs: giant-head finishing420f 15→12 and staff montage3600f 116→105. Random/timing divergence changes the work and event sequence, so these are finite observations, not a clean fixed-work performance attribution or a promise of general FPS improvement. Normal/busy NMI counters are reported separately; loading/blanking can also affect updates. Do not sum overlapping sample frames as unique play coverage.

## Why some images, outcomes and sounds differ

The original idle loop advances a PRNG using spare CPU time. Faster OAM work changes the number of idle iterations. In a 30f B3 sample, original/control/fast make 2942/2948/3322 idle PRNG calls. The first spawned-object position difference was traced to the original code's E8 random read. A control build can also diverge because its boot/branch layout has small timing overhead. See `rng-timing-analysis.md` and `b3-slogra-divergence-diagnosis.json`.

This explains documented random-dependent enemy/projectile/animation changes; it does not excuse every possible difference automatically. No confirmed stop or display-corruption defect was found in these finite samples. One long slow-control Slogra attempt died and restarted normally; its large APU transfer count was not state corruption.

## Audio evidence and limitations

- Gear600f: all three raw stereo float64 streams are exactly identical (479260 stereo samples,48kHz; SHA256 `1267537d7b137e5070f3176b248304b35bfecd1971d2a3eaa3843de4674e1acc`).
- Raw APU writes can differ because the same port2/3 transfer pair is repeated while handshaking. Reports compare command-value and normalized payload sequences separately, and retain the stricter interleaved comparison. Matching these is not sample-identical audio.
- Death/revival music command160 arrives three frames earlier in FastROM; the approximately52ms PCM offset is consistent with this. Aligned later music spectral cosine0.99521/envelope correlation0.99196. Death-effect waveform differences remain; no listening-equivalence claim.
- Chandelier crossing: normalized payload/command stream matches. Music starts two frames/about32ms earlier while later sound effects keep their video-frame timing. Mixed PCM therefore does not align with one global offset. No nonfinite samples or ≥10ms all-zero run were observed.
- ED-entry1200f: control PCM is identical; fast correlation0.99410 and energy ratio0.99974, one-second offsets0–3samples, no long silence/nonfinite values.
- Final-blow120f: command0xA0 arrives original/control31f versus fast28f, consistent with about52ms PCM advance. Commands and517 normalized payload pairs match, but waveform correlation after alignment is only about0.56. Its perceptual character is unverified; it is not called identical or definitively corrupted.

Audio data and sound assets are unmodified. Audible timing can still change. No full soundtrack or human listening pass is claimed. Zero captured APU writes alone are not evidence of audio equivalence; the ED montage report explicitly avoids that inference.

## Reproducibility and instrumentation

`tools/run_route.py`, `compare_sample.py`, password routes and recorded input files reproduce ordinary segments. `route_provenance.py` follows successful state ancestry back to cold boot; `replay_provenance.py` independently reproduced all24 original Slogra checkpoints byte-for-byte. Final-boss/ED and giant-head ancestry are also recorded, without exporting their states.

The normal expanded frontend binary is SHA256 `f259b43f7d87c4d0ca8faaf26d5ad972bc75ae669849da2c5bcf15872b17fc2a`. A later frontend adds only `SFC_ALL_OBSERVERS_OFF`; binarySHA256 `56932d28d709907b258f6ac1438f15abf158044905ba93a1566743ad24d054de`. With instruction, transfer and memory callbacks all null, each build's A1270f run exactly matches its observed video/audio/sample counts, lowRAM and serialized state. See `all-off-observer-comparison.json`.

Earlier files called `late-off-*` disable instruction/transfer hooks but retain the memory hook. Their OAM/NMI counters and per-routine high-ROM classification are invalid and excluded from aggregate measurements. Their output-equivalence result remains valid. All intended observed samples report no high-mirror reads outside the audited OAM interval.

The static OAM audit covers227 linear instructions and41 local control sites, unchanged body bytes, no PHK or indirect/long control transfer, and internal branch targets. It is not a formal whole-game proof. Builder tests reject wrong hashes/sizes; IPS generation is checked by an independent round trip and package CRC.

## Unverified scope

No uninterrupted whole-game run, every stage/boss, real hardware, other emulators, all input states or all sound effects. Gaibon defeat, Death battle, full stage6 collapse/boss, the second rotation and exit of4-2, and the rest of stage4 beyond representative rotation are not covered. Normal source-state reloads and failed play attempts were used. Owner play feedback remains relevant.

ROM/state/frame/audio files stay private and are not committed. A state-containing recovery ZIP was retained locally because its Drive upload was not authorized; it is not a completion requirement. The repository holds code, inputs, hashes and numeric reports only.

## Read-only references

Japanese manual: https://www.nintendo.co.jp/data/software/manual/WUP-N-JA9J-JPN.pdf . Normal passwords: https://revelation12.sakura.ne.jp/history/data/09_01.htm . Ordinary stage/final-boss routes: https://castlevania.jp/a_main/08/index.html . Japanese whip/heart mechanics: https://hanage.kuma.tokyo/sfcdrcl.php . No third-party executable or ROM was downloaded or run. Prior FastROM implementation disclosure remains in TECHNICAL.md.

## Publication status
The final report and key comparison/terminal evidence are saved with the earlier checkpoints. A bulk tree write for all remaining late-game input/run archives did not return; its expected tree was not found by read-only verification. Those additional detailed archives, including `df-ending-continuation.json`, remain local. The final technical conclusions are backed by the aggregate reports here; do not assume every referenced private replay artifact is downloadable from this repository.

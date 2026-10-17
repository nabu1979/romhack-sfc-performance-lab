# Recovered Goemon measurements and second workspace interruption
2026-10-17 03:20 UTC. Candidate status remains experimental; no release ZIP.

## Fresh verification after reconstruction
The private source ZIP and extracted ROM were downloaded again and verified against the intake hashes. The preserved builder regenerated the exact fast2 and control2 hashes; three builder tests passed. The rebuilt frontend SHA-256 was 3c1a619ac73f47e927d0ad216bc684bedde00e64aed3f35e1026c9c9f326e9b3.

Source and fast2 each completed 1,200 cold-boot frames and 1,200 start-sequence frames. The start sequence matched every video hash, dispatch counter, ordinary-play dispatch count, pause marker and busy-NMI count. Actual hardware FastROM initialization was used, not a state override, for these cold-boot paths.

Normal unpaused gameplay NMI completions in the start sequence (368 samples each):
| Metric, master clocks | Source | Fast2 |
| --- | ---: | ---: |
| Mean | 167644.22826086957 | 162591.50543478262 |
| Median | 163635 | 158260 |
| Maximum | 206598 | 201956 |

This is a 3.01% reduction in observed whole-NMI work, not a measured FPS increase. Both versions completed the same 368 ordinary-play dispatches.

A matched-state 1,200-frame movement/attack/jump sequence completed 1,200 ordinary-play dispatches and zero busy NMIs in each version. Whole-NMI mean cost was 176161.98 -> 170039.345 master clocks (3.48% lower); maximum was 277520 -> 270370. The source was already keeping up in this scene. Enabling MEMSEL through the measurement override was necessary when loading an original state into fast2, and is recorded in run inputs; it is not a substitute for the separate cold-boot test.

## Pause now verified by the actual flag
At a naturally reached town state, Start was pressed at frames 0..2 and 120..122. Each version completed 300 frames with exactly:
- $006A=1 / $006C=0: 15 frames (fade into pause)
- $006A=1 / $006C=1: 105 frames (paused)
- $006A=2 / $006C=2: 15 frames (fade out)
- $006A=0 / $006C=2: 165 frames (resumed)
- 165 ordinary-play dispatches

This verifies that pause activated and ordinary gameplay dispatch stopped, unlike the earlier script-only check. It does not imply pixel/audio equality for the pause sequence; that comparison had not been collected.

## Still unfinished
A 2,400-frame no-input source/fast2 comparison completed, but the collected source trace remained in state $000A throughout; this was not a demonstrated death test. The script later intended to position the character among enemies and compare death/revival failed at process creation with exec-server transport disconnected; do not treat it as started or passed.

Previously observed night-scene raster-boundary residuals still require recollection and full-region investigation. No second-player, boss, full-game or real-hardware verification has passed. No scene with demonstrated actual slowdown reduction has yet been established.

## Counter semantics
$003A is incremented at $008454 before pause handling. It is an engine dispatch counter, not simulation FPS.
$006A/$006C are pause/state-phase flags. $00ADD8 counts unpaused game-state dispatches; $00B0D1 is the state-$000A path, still requiring context for death/animation distinctions.
$0080F3 includes both real reentry and deliberate waits where $003C=$0080. $1E2A!=0 uses a third NMI route. The frontend records branch context instead of calling all busy NMIs slowdown.
Whole-NMI duration is measured between observed entry and corresponding return with nested IRQ stack tracking; it includes the handler's work and interrupt timing.

## Evidence retention
The above values were printed and checked before the interruption. At approximately 03:16 a new process creation failed; by 03:20 the reconnected workspace no longer exposed the recovery directory. This establishes present unavailability, not proven deletion. The raw states, screenshots and traces are not recovered by this report. Sources are preserved in the recovery directory in this repository. Fresh runs must restore private inputs and recollect raw evidence; do not silently present these aggregates as a surviving downloadable dataset.

No ROM is stored in GitHub. Gradius III, Chou Makai-Mura and Enhanced Arthur results are not altered by this checkpoint.

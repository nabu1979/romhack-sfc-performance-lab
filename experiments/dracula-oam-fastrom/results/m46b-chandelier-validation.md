# Stage 6 chandelier validation

## Outcome
- Reached upper chandelier room 27 from the naturally reached room-26 state `m46-stage6-platform2late.state`, using original-ROM controller inputs only.
- Completed boarding, traversing and leaving the first chandelier in one reproducible 740-frame input sequence. The original, control and FastROM builds all finished at room 27, x=1707, y=101, HP=3.
- All 740 video-frame hashes and 740 OAM-call output hashes matched the original build for both control and FastROM. Normal NMI=740, busy NMI=0 in all three builds. This is finite representative coverage, not a full-game guarantee.
- Continued ordinary-input exploration across the small intermediate platforms and onto the second chandelier. The furthest recorded safe continuation is `m46b-chandelier-two-leftinner.state` (room 27, x=1367, y=117, HP=3). This continuation is exploratory and is not the principal three-build comparison.
- Stopped additional exploration as requested. The collapsing section and Stage 6 boss have NOT been reached or validated.

## Finite comparisons
| Sample | Frames | Original OAM clocks | Control OAM clocks | Fast OAM clocks | Reduction vs original | Control/Fast video+OAM differences |
|---|---:|---:|---:|---:|---:|---|
| idle | 360 | 21,021,240 | 21,021,080 | 18,028,600 | 14.2363% | 0 / 0 |
| board | 240 | 14,123,880 | 14,124,080 | 12,113,060 | 14.2370% | 0 / 0 |
| cross | 740 | 39,159,298 | 39,159,698 | 33,562,114 | 14.2934% | 0 / 0 |

The reduction is for measured OAM subroutine clocks only. It is not total frame-time or gameplay-speed improvement. No busy-NMI reduction can be claimed here because all sampled builds already had zero busy NMI.

## Audio caveat
The raw APU command streams differ in these runs, including original versus control. The comparison script's boolean and write counts do not establish audible corruption or audible equivalence; detailed audio/timing audit remains with the parent task. No audio pass is claimed by this report.

## Reproducibility
- Source for principal crossing: `private/m46b-sixone-top.state`
- Controller input: `tools/m46b-chandelier-cross.inputs.txt`
- Principal report: `results/m46b-chandelier-cross-comparison.json`
- Principal end states: `private/m46b-chandelier-cross-{original,control,fast}.state`
- Natural route catalog with source/target states, frame counts, inputs and SHA-256 hashes: `results/m46b-chandelier-route-catalog.json`
- Three evidence screenshots: `results/m46b-chandelier-evidence.png`
- Additional reports: `results/m46b-chandelier-idle-comparison.json`, `results/m46b-chandelier-board-comparison.json`

Each emulator invocation was bounded to 90 seconds, one CPU core and 2 GiB address space by the existing bounded runner. No ROM or existing source file was edited by this worker; outputs are new `m46b-`-prefixed files. No external uploads occurred.

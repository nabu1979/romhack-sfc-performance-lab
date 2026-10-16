# Actual FastROM v5: masked first-demo transition

## Result

**Pass for this finite transition.** The actual accelerated v5 reproduces the saved-bank-to-HDMA dependency, but both changed BG3 registers reconverge under forced blank on the next scanline, well before display is enabled. This check uses the actual `private/fastrom-v5.sfc`, not the slow-timing control.

All frame numbers below are zero-based global frames. The observed transition is three frames earlier than the original: **2946** instead of 2949.

## Direct evidence

| Event | Master clock | Global frame / scanline | Observed state |
|---|---:|---|---|
| CPU `$81AE4C` saves caller bank to `$000120` |1,052,824,480|2946|`$81`; this is the final writer before HDMA reads it |
| HDMA writes `$2111 ← $81` |1,052,954,144|2946 /112|Horizontal offset 33,192; forced blank 1, BG3 main/sub 0 |
| Next scroll byte `$2111 ← $1F` |1,052,954,152|2946 /112|Horizontal offset 8,065; replaces shared scroll latches with the same byte as original |
| HDMA writes `$2109 ← $81` |1,052,954,176|2946 /112|BG3 map address 32,768; forced blank 1, BG3 main/sub 0 |
| HDMA writes `$2111 ← $25` |1,052,955,504|2946 /113|Horizontal offset 9,647, identical to original |
| Next scroll byte `$2111 ← $A9` |1,052,955,512|2946 /113|Horizontal offset 43,301, identical to original |
| HDMA writes `$2109 ← $25` |1,052,955,536|2946 /113|Map address 9,216; **both registers now match original** |
| CPU `$008362` first clears INIDISP forced blank |1,064,219,210|2978 /249|Horizontal offset 0, map address 23,552 (`$5C00`), BG3 main/sub 0; all match original's first enable state |
| First nonblack output |—|2980|First 17 visible frame hashes match original at the three-frame phase offset |

The 385 watched DMA events in v5's transition frame align one-to-one by address/direction with the original transition. Exactly six watched transfer values differ: four reads of `$000120`, plus the two real writes to `$2111` and `$2109`. The differing byte is `$01 → $81` in every case.

There are six logged states with differing BG3 horizontal-offset/map values. Every one has forced blank enabled and BG3 disabled on both screens. All remaining watched transition-frame BG3 states match after scanline 113. There are 11,263,674 master clocks between complete reconvergence and first display enable, 32 frames later. Every logged state before that first enable has forced blank set. As in the earlier source audit, the foreground CPU interval between the affected HDMA writes and the next-line restoration is the scheduler, not a display-enable path.

This establishes masking of the actual accelerated phase. It does not erase the real PPU-write difference or make the two DMA streams byte-identical.

## Replay identity and noninterference

- Resumed the supplied cold-run state `private/runs/candidate5_2850.state` for 150 frames, ending at 3000.
- Used the existing isolated logging-only `dma-trace/register-probe`; no parent source, ROM, emulator objects, or builder was edited.
- One run, 17.18 seconds, successful exit, bounded to 90 seconds and one CPU core.
- All 150 video hashes, audio sample counts, and audio hashes equal the existing `candidate5_3000` cold-run chunk.
- **The final serialized state and complete WRAM dump are byte-for-byte identical to the existing cold run.** This verifies both state compatibility and that the logging replay reproduced the candidate run.
- The first 17 visible video frames also match original frames 2983–2999 at the expected three-frame phase shift. This is a video phase comparison, not a claim of frame-aligned original/v5 audio equivalence.

## Reproduce and inspect

- `dma-trace/analyze_candidate5_masking.py`: assertions and summary generation.
- `dma-trace/candidate5-proof-summary.json`: all checked findings, exact events, hashes, and scope.
- `dma-trace/candidate5-selected-register-events.csv`: concise timeline.
- `dma-trace/candidate5-register150.register-audit.csv`: all 1,422 watched events.
- `dma-trace/candidate5-register150.execution.json`: command, input-state path, binary identity, execution limits and result.
- Corresponding frames-AV CSV, serialized state, and WRAM preserve replay evidence.

The logging filter covers the bank 00/80 CPU register aliases used by this audited path and the actual DMA addresses. Its `dot` column is the PPU master horizontal counter, not a pixel coordinate. The 385 watched transfers are not a complete all-bus transfer stream. No broad new emulator runs were needed.

## Scope

This clears the identified first-demo stack/HDMA-transition concern for the exact v5 ROM below. It does not certify every stage, every future saved-PBR overlap, another ROM revision, or SA-1 timing. Preserve the separate gameplay/control validation requirements.

- v5 ROM SHA256: `be1abb3b6e80610bc871757d24853fcc42df9f94f569a41ff1a1a09cb016eff6`
- Input state SHA256: `43cbf1244d21eb71076599401043041a8d1687cd7f994f54f257edf8a7006c21`
- Logging binary SHA256: `5bfb670ef7dc2b06321a34f1f862ead6cd8d46e051a98e533dd75a37742bf71c`

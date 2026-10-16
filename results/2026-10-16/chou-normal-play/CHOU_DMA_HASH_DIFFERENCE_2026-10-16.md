# DMA hash difference: original versus v4 slow control

## Conclusion

The 51 differing frame hashes are one cumulative-hash divergence, beginning at zero-based global frame **2949** (local frame 549 of attract3000). There are **six actual differing transfer events in that frame**, not 51 independent DMA failures.

The cause is **saved PBR data in WRAM being consumed by HDMA**, not a source-address alias. Four reads of `$000120` return `$01` in original and `$81` in control. Two of those bytes are actually written to PPU registers `$2111` and `$2109`.

For this exact tested transition, targeted tracing proves the changes are invisible: forced blank is enabled and BG3 is disabled on both screens during the affected scanline; identical HDMA writes restore both changed BG3 registers on the very next scanline. Display is not enabled until 32 frames later. Video/audio remain identical through the first nonblack output and the rest of the 40-frame focused replay.

This establishes a benign, masked hardware-register difference for this finite route. It does **not** establish byte-for-byte DMA equivalence, or prove that every other potential stack/HDMA overlap is masked.

## Exact cause

Task zero executes JSL `$01A728` at original CPU `$01AE4C`; the mirrored caller is `$81AE4C`. Native JSL saves return word `$AE4F` at WRAM `$011E–011F` and its caller bank at `$0120`.

The focused CPU log directly records the write:

- Clock 1,053,916,266, original PC `$01AE4C`: `$0120 ← $01`.
- Same clock, control PC `$81AE4C`: `$0120 ← $81`.

After the target frame, the two complete WRAM snapshots differ only at `$0120`. The yielded task's return frame remains on its own stack while the main scheduler uses S=`$0275`. HDMA subsequently reads that task-stack byte.

The complete target-frame transfer streams contain 3,306 events each. Every event's address, read/write direction, and master-clock timestamp matches. Only these values differ:

| Event index | Master clock | Transfer | Original / control |
|---:|---:|---|---|
| 1872 | 1,054,024,956 | Read `$000120` | `$01 / $81` |
| 1873 | 1,054,024,964 | Read `$000120` | `$01 / $81` |
| 1876 | 1,054,026,236 | Read `$000120` | `$01 / $81` |
| 1877 | 1,054,026,240 | Write `$2111` | `$01 / $81` |
| 1884 | 1,054,026,268 | Read `$000120` | `$01 / $81` |
| 1885 | 1,054,026,272 | Write `$2109` | `$01 / $81` |

The observer hashes source reads and destination writes, including HDMA control/table reads. Replaying all 3,306 events from each run's frame-548 cumulative hash reproduces its recorded frame-549 hash exactly. Thus these six events fully account for the first divergence; no missing source-address normalization is needed.

## Why these two register differences are masked

A logging-only private probe copy reads the actual pinned bsnes PPU state after the writes. It changes no emulated data, timing, ROM, or instruction flow.

- Initial state: forced blank=1, brightness=15.
- At both differing writes, PPU scanline=112, forced blank=1, BG3 main-screen enable=0, BG3 sub-screen enable=0.
- `$2111` first produces horizontal offsets 424/33,192. The immediately following identical second scroll-byte write leaves offsets 7,937/8,065. It also replaces the shared scroll latch with identical data, so the later `$2112` writes do not inherit the changed byte.
- At clock **1,054,027,608**, scanline113, the next identical `$2111` write gives the same horizontal offset 9,647 in both runs. The next byte gives 43,301 in both.
- At clock **1,054,027,640**, scanline113, identical `$2109 ← $25` restores the same tilemap address 9,216 in both runs.
- Forced blank remains enabled through this reconvergence. The scheduler code running between these transfers contains no display-enable write; the complete transfer stream contains no intervening DMA write to INIDISP.
- The next NMI also resets BG3 scroll via `$008A47/$008A4A` and the BG3 map via `$008294`, with the transition-specific override at `$008305`.
- The first `$2100` write clearing forced blank is clock **1,065,291,334**, focused frame32 (global2981), at CPU `$008362`. At that point both BG3 horizontal offset and map address are identical (0 and23,552).
- First nonblack rendered output is focused frame34, global2983. All 40 focused frames have identical original/control video, audio-sample counts, cumulative audio hashes, and transfer-event counts.

## Method and artifacts

1. Inspected all 16 existing original/control attract chunks through9,600 frames. Only local549–599 in attract3000 differ in DMA hash; the hash is cumulative per process/chunk.
2. An initial broad transfer capture hit its fixed90-second bound before the target frame. It is explicitly incomplete and is not used as target-frame proof.
3. Replayed549 frames from each existing attract2400 state with observers disabled to obtain a precise pre-target state. Every video/audio result in that prefix matched its corresponding existing run.
4. Captured one complete frame's transfer stream with the existing probe snapshot.
5. Built a separate logging-only frontend under this audit directory and replayed40 frames sequentially. The original emulator/core objects were reused; parent source, binaries, ROMs, and builders were not modified. The focused video hashes also match the corresponding existing attract3000 frames.

Evidence under `dma-trace/`:

- `proof-summary.json`: asserted findings, identities, and hash reconstruction.
- `proof-selected-register-events.csv`: short side-by-side CPU/PPU timeline.
- `frame549-transfer-differences.json`: exact six event differences.
- `original-frame549.job-transfer.tsv` and control equivalent: full target-frame transfer streams.
- `original-register40.register-audit.csv` and control equivalent: complete watched-register evidence.
- `analyze_dma_difference.py`: reproduces all listed comparisons/assertions.
- Separate execution/build records and source/binary hashes preserve the experiment identity.

## Implication for further candidates

Saved return banks cannot be treated as globally unobservable merely because CPU code restores them only as control flow. The hardware DMA engine is another consumer. Update the earlier bank-mirror audit's global qualification accordingly.

Do not normalize away these PPU-write differences in an exact-DMA comparator. Label this particular difference as traced, forced-blank-masked, and reconverged before visible output. V5, actual FastROM timing, SA-1 timing, or other task-root changes require their own timing/state check at this transition; this slow-control proof does not automatically transfer to them. A conservative alternative to evaluate is leaving task-zero's root in bank `$01`, which removes this identified `$81AE4C` saved-bank source, while retaining separately audited closed kernels. No patch change was made here.

## Actual FastROM v5 follow-up

The actual accelerated v5 was subsequently checked from its cold frame-2850 state. Its equivalent event occurs at global 2946; the two changed registers reconverge under forced blank on scanline 113, first display enable is 2978, and first nonblack output is 2980. See `CHOU_FASTROM_V5_TRANSITION_2026-10-16.md` and `dma-trace/candidate5-proof-summary.json`. This extends the finite masking result to the exact v5 identity in that report, not to other candidates.

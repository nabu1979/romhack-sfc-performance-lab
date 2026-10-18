# Contra Spirits (Japan) FastROM v0.2: finite expanded validation

## Identity and change

The owner-provided, headerless Japanese revision-0 image is 1,048,576 bytes, SHA-256 `61f42097ef04b8c0605fad8f994e8ed14a7a6408abf33a02b9a71b5049efca21`. The original remains untouched. v0.2 is `21f82f897bfbd977ee51ccc5b1d657dd892c41c181a1849b1882aa49bc469617`; its same-layout, slow-access control is `68d93d157ad73846f67fb7a13f3b5c5aaacaa0b0d46a684c8fabda52d89a5f3a`. Exactly 98 original bytes differ. No HP, checkpoint, difficulty, player, weapon, level, asset or music changes are included in either ROM.

The existing seven scoped long calls still use the mirrored original `$00:E91B..EB7E` object/OAM routines in bank `$80`. The body is byte-identical, SHA-256 `539244c67da53b665b071d1b4bb0bc4866141e4de0b7fdf9c50fdcef9c60e0e1`. v0.1 was an early playable; its late-stage visual issues below are superseded by v0.2.

### Two real visual regressions found and fixed

1. Stage 4 helicopter/missile flight: v0.1 changed 106 of 900 sampled pictures. Live channel-6 HDMA reads WRAM `$7E:3800` into BG1 horizontal scroll. At frame421, the same DMA clock1286941572 read `$7E:3806` as00 in the source and01 in v0.1. The write at scanline48/h1136 produced a one-pixel helicopter band (4,640 upscaled changed pixels); later missile bands had1,456 changed pixels. This was not unequal gameplay or a screenshot-alignment artifact.
2. Sarl roulette/scaling: v0.1 also raced live channel-7 indirect HDMA to BG2 vertical scroll. During frame68, entries `$7E:E942/E944/E946/E948` were05 in the source and04 in v0.1 at scanlines55–58. The emergence window had small but real picture differences, including48 changed pixels at frame68 and600 at frame96.

v0.2 switches MEMSEL to0 before each live-table sequence. It does not alter DMA/HDMA, PPU registers, table algorithms or game speed multipliers. Original ROM timing is retained through Stage4 flight, and through Sarl/final flight/ending. The native completed-scene exit restores MEMSEL1 for the accelerated build (0 for the control). The common scene initializer is unchanged. A lost life within a protected sequence stays protected; a completed clear or game-over fade returns through the native mode9 exit. NORMAL next-loop and HARD result paths share that exit.

| Original CPU location | File offset | Guarded change | New code |
|---|---:|---|---|
| `$04:9024` | `$021024` | original `LDA #$000B; STA $46` → JSL+NOP | `$00:FFA0`, reproduce the original store and A/P result, explicit 8-bit bank00 MEMSEL0 store |
| `$00:A864` | `$002864` | original `LDA $1F8A` → JSR | `$00:FF6D`, preserve P, byte MEMSEL restore, then original-width LDA and RTS |
| `$1D:BE98` | `$0EBE98` | original `JSL $00:90A8` → JSL | `$00:FFB3`, preserve P, byte STZ MEMSEL via native DB05 I/O mirror, tail-JML original callee |

The exit-only14-byte wrapper runs only after `$36` signals completion. It preserves M/hidden-A semantics and all original flags except the N/Z intentionally produced by the original LDA. Native entry has DB05/M16/X16; the explicit long store is DB-independent. The final tail-JML preserves the original return stack. Native entry has DB05/M16/X16. Free-space/original-byte guards, reset/header nonoverlap, checksum, exact hashes and unchanged routine body are tested. No 16-bit store accidentally reaches `$420E`.

## Finite coverage and what counts as reaching it

The purpose is representative regression checking, not a demand for an exhaustive playthrough. `results/release-summary.json` is the final gate record; per-case comparisons retain raw failures instead of silently relaxing tolerances.

- Ordinary power-on, title/options, movement, jump, shooting, pause/resume and the earlier natural Stage1 2P vehicle load remain covered. A fresh v0.2 cold run and heavy-window replay are included.
- All six stages have1P entry comparisons using the Japanese game's controller stage-select command. Stage2/5 rotation has1P, 2 PLAYERS A split-view and B shared-view samples. Final v0.2 repeats representative A/B Mode7 cases and ordinary2PA Stage6 entry/action.
- Stage3 wall/climb and Jaba attack/defeat; Stage4 robot checkpoint fight, helicopter grab/flight, missile presentation/assisted final defeat through Stage5 entry, death/game-over/continue; Stage6 Gomera, Kimkou, Metal Alien and Gyaba representative attacks/transitions are sampled.
- The HARD route includes Sarl roulette, brain scaling/defeat, helicopter attachment, additional final brain, defeat/explosions, congratulations cards, entire staff roll, FINAL SCORE and Start back to title. The final-score source enters global mode14 at frame383 of the terminal chunk, then remains at `$1C00=2` awaiting Start. The return-title sample reaches mode2.
- Frozen HP/checkpoint fixtures are applied only by the test frontend, guarded by expected WRAM values and recorded verbatim. Some finishers reduce HP then use an ordinary projectile/bomb; Kimkou/Gyaba/Stage4 target branches also use a forced-negative-HP transition. None is represented as a full-health normal fight clear. A separate Kimkou sample demonstrates a genuine projectile hit from prepared HP0. The primary ending ancestry still uses the explicitly recorded negative-HP route.
- 1P/2P differences are tested in representative entry, Mode7 and heavy scenes. Every boss has not been repeated with both players or every weapon. The final HARD ending route is1P.

The primary route and all intermediate inputs are preserved in the provenance graph. A save state is never treated as an unexplained starting point: `replay_case.py --recursive` rebuilds ancestors from power-on using owner-local ROM/firmware. No ROM-derived states, RAM dumps, screenshots, audio, raw traces or emulator binaries are included in this repository.

### Same-state scope versus native protection entry

A leaf comparison starts source/control/fast from the same complete source state and controller stream; only the ROM and explicitly stated MEMSEL initialization differ. This isolates changed work, but it is not a single uninterrupted patched-ROM playthrough. `v02-sarl-native-entry` starts before the new hook and observes MEMSEL0 at native frame899. The Stage4 hook is likewise crossed natively at frame314. Protected continuations explicitly use MEMSEL0; setting auto-fast1 on an already-initialized old save would bypass the intended protection. Start v0.2 from power-on rather than loading a v0.1 mid-flight/roulette save.

## Measurement and qualifications

Pinned official bsnes core: `78474e5d39f58872dc21aca18cf9eb583b147fe7`, with the existing lab observer hooks. The core was not changed for this task. Accurate PPU/DSP, no fast math/hotfix/blur, entropyNone, fixed seed0, SCPU/SA1 overclock100. The frontend and core-object hashes are recorded. Existing recovery provenance and build method are at `../../goemon-rev2/recovery/` in this repository. Runtime uses bounded one-core jobs and no network.

The observer records actual long-call returns, executed handler destinations, CPU high-ROM bus reads, DMA streams, frame images/audio, low RAM, and full-WRAM/register/path job signatures. Only the stack page `$1D00..1DFF` is omitted from the full-WRAM digest because JSL return-bank bytes necessarily differ. Equal-input output comparisons also require equal input registers. Placeholder empty event/state-dispatch counters are not coverage evidence. Hashes summarize finite observations, not a mathematical proof of the whole game.

An early high-ROM scope alarm was an instrument attribution error: the interrupt dummy read had actual address `$80:EA67` while the last instruction callback still named `$01:D004`. Scope now uses the actual bus address, not a stale PC. The range remains exactly `$80:E91B..EB7E`; it was not broadened to hide an access. The failing historical diagnostic is retained. Observer-off checks compare complete serialized machine state and video/PCM, so the measurement callbacks do not become the cause of the tested behavior.

### Speed result

In the natural two-player Stage1 vehicle replay,360 displayed frames contain346 source/control game updates and14 busy NMIs, versus360 updates and0 busy NMIs in final v0.2. These are actual game-update/busy-NMI counters in an active scene, not intentional title/transition waits.

There are1,038 matching basic logical jobs. The stricter630 jobs with equal full-WRAM/register input/output and normalized instruction path take18,032,490→15,684,030 elapsed master clocks (13.02349% less). They perform1,114,800 identical eligible high-ROM reads each; with MEMSEL1 throughout this sample,8→6 clocks per read accounts for2,229,600 saved CPU bus clocks. The elapsed difference also contains refresh/DMA interaction. A51-job subset without in-job DMA/NMI takes33,508→27,920 clocks;2,754 reads account for5,508 bus clocks and the remaining80 clocks are timing/refresh interaction. This is targeted routine work, not a13% whole-game speed increase. High-ROM read counts alone are not savings in protected MEMSEL0 segments.

DMA/HDMA bandwidth, PPU work and deliberate waits were not accelerated. Faster CPU work may change wall-clock command onset or later gameplay/RNG scheduling. Fixed video-frame windows with different logical progression are not equal-work speed tests. Unmatched or unequal-input jobs are excluded from fixed-work cost claims.

### Exact comparisons and narrowly qualified timing cases

The authoritative final-hash cases use the `v02-` prefix. Three release classes remain separate:

1. Strict source/control frame equality. This includes both repeated Mode7 A/B entries, Stage6 2PA, Stage4 protected flight/continue, Sarl protected entry/roulette, HARD result and return to title. All tested final protected pictures match the source; the heavy active window intentionally advances more logical updates.
2. A proven frame-cutpoint exception for cold boot. Only six early audio frame records differ (65,81,88,89,146,147); whole PCM is byte-identical (34,502,864 bytes), and all frame DMA records are identical. The explicit diagnostic also checks a complete, matching DMA window. The raw strict comparison remains false.
3. Two named native-exit timing variations, after all-dead and after Stage4 clear. Every tested visible frame, update, mode, stage and life count remains equal. Physical APU program/command order is identical for Stage4 clear (52,261 writes); death differs only by one repeated `$2140=FF` handshake poll (426→427 repetitions). Its source retry loop is `$00:991C/991F`. Matched command-run start differences are −80..272 master clocks for death and −1,832..78 for clear. **Whole PCM is different**, including its final samples; a simple global sample shift does not explain it. This is explicitly an SMP/DSP timing/phase variation, not waveform or listening equivalence.

The Stage4 exit trace also explains every DMA difference. Four identical events cross frame1588→1587 by16 clocks. At frame1616 there are286 changed address/value events, including114 writes to window edges `$2128/$2129`, sourced from the open-bus `$05:3827..38B1` region. Both PPUs are forced blank from frame1615; every changed edge write occurs during that blank interval. Both edges converge to the same0 at scanline84 of frame1616, and all subsequent edge writes agree before first unblank at frame1619/scanline237. Window2 is enabled, so the qualification is specifically **forced-blank masking and proven convergence**, not a claim that window2 is unused. The rolling DMA hash stays different afterward although the actual event streams have converged. `v02-native-exit-qualification.json` retains the exact checks and PCM differences.

These are named qualifications, not a blanket tolerance. Unexplained visible writes, omitted audio commands, altered equal-input job results or return errors remain failures. `check_stream_equivalence.py` additionally rejects incomplete/unequal frame counts, empty/short PCM, mismatched input/state/fixture provenance and incomplete or noncovering DMA traces. Eight negative/positive unit tests exercise these guards.

An earlier, unreleased102-byte candidate restored MEMSEL in every common scene initializer. It created unnecessary normal-entry timing changes, including Mode7 S2/2PB audio-phase variation. That design was replaced with the98-byte exit-only wrapper; fresh normal-entry tests are strict again. Historical `final-` and `revised-` filenames refer to those earlier candidates, not the delivered v0.2. `RESULTS-GUIDE.md` identifies hashes and authority. Protected ending/fight samples are carried only after final-ROM reruns show byte-identical complete state, AV, jobs and RAM and no execution of the changed restore locations.

A separate observer labeling error was corrected: only real I/O banks are now treated as PPU/APU, and APU mirrors are normalized. Earlier logs also contained WRAM addresses such as7E:2140; the comparison parser filters them rather than counting them as sound commands. This does not alter emulation or the exact machine-state comparisons. Final observer-off tests cover protected hooks, heavy work and the terminal exit.

Faster CPU work can change APU command timing even when command contents match. Full-game listening equivalence, and phase-identical audio in the two qualified native exits, are not claimed. The genuine same-update HDMA picture regressions were fixed; they were not waived as timing or RNG.

## Reproduction

Python3 standard library is sufficient for ROM-free tests and guarded patching. Use only the owner's exact original image. The original base builder is `../tools/build_patch.py` relative to this folder.

```sh
python3 tools/test_revision.py
python3 tools/build_revision.py /owner/original.sfc /owner/fast-v0.2.sfc --base-builder ../tools/build_patch.py
python3 tools/build_revision.py /owner/original.sfc /owner/control-v0.2.sfc --base-builder ../tools/build_patch.py --slow-control
```

For emulator reconstruction, use the existing pinned lab core build and compile this frontend with `tools/build_probe.py UPSTREAM CORE_OBJECT_DIRECTORY OUTPUT`. Supply `CONTRA_PROBE`, `CONTRA_ROM_DIR` (original.sfc/control.sfc/fast.sfc) and `CONTRA_IPL_ROM`; no implicit ROM download occurs. Build historical variants when reproducing historical diagnostic leaves. `inputs/index.json` is lossless run-length encoding of the exact controller/fixture text; the loader verifies SHA-256 and can read it directly or materialize it with `tools/materialize_inputs.py inputs`.

```sh
python3 tools/replay_case.py hard-ending-return-title-original --recursive --verify-state --output-root /owner/contra-replay
python3 tools/replay_case.py final-sarl-native-entry-original --variant fast --name check-native-sarl --output-root /owner/contra-check --recursive
```

`--variant` changes only the requested leaf, not ancestor ROMs. Historical expected state hashes are checked when `--verify-state` is requested. ROM fingerprints and explicit MEMSEL/fixture records prevent presenting foreign-region or unexplained prepared states as equivalent evidence.

## Remaining limits

No uninterrupted normal full-game clear, exhaustive enemy-handler/weapon/2P branch proof, physical hardware, other emulator, PAL/US/other-revision ROM or every audio event is claimed. The protected flight/final sequences intentionally forgo FastROM savings. This finite release can be played privately, with any owner-observed issue reproduced and fixed from a concrete scene/input report. The original and all earlier evidence remain preserved.

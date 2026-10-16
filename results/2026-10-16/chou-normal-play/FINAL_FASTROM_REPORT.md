# Chou Makai-Mura: normal-play FastROM build

The selected normal-play build is FastROM v5, SHA-256 `be1abb3b6e80610bc871757d24853fcc42df9f94f569a41ff1a1a09cb016eff6`. It is a 1 MiB LoROM FastROM conversion, not an SA-1 release. The owner-supplied headerless Japanese revision-0 source is SHA-256 `514cfb608ef9107739795623973f18ff3aea48eb6c7509e63f957edd10e52378`. No external ROM was acquired.

## Scope of the ROM changes

Exactly 178 bytes differ from the original, all within the audited patch set: a reset MEMSEL initializer, bounded high-bank code-entry operands, FastROM capability byte, and checksum fields. No game data, difficulty setting, timer parameter, motion/spawn algorithm, graphics or sound asset is changed. Original hardware arithmetic waits and vectors remain intact. This image starts normally from the title screen and contains no automated controls, invincibility, stage forcing or test-only shortcut.

The portable builder checks the exact source hash, refuses existing output/manifest paths, and uses exclusive file creation. Tests include invalid inputs with Python optimization enabled, both expected output hashes, checksum and original-file preservation, including a hardlink destination. The IPS independently reapplies to the owner’s source and produces the exact selected ROM.

## Attract timing and logical-state results

| Sequence | Logical updates, both | Original non-update frames | FastROM v5 non-update frames |
|---|---:|---:|---:|
| First demo | 1,012 | 0 | 0 |
| Second demo | 2,332 | 25 | 3 |
| Repeated first demo | 1,012 | 0 | 0 |

The second sequence spans 2,357 frames between first/last updates in the original and 2,335 in v5. The 25-to-3 result is an 88% reduction of these observed update gaps, not an 88% increase in overall game speed. Maximum inter-update spacing remains two frames in the second sequence. The first demo was already updating every frame and is not claimed to look faster.

All 4,356 logical normalized object-record updates, scheduler slots and camera-X values match the original. The first and repeated demo OAM/camera-Y values match throughout. In the accelerated second demo, 34 OAM hashes and 30 camera-Y values differ at matched logical updates; the same-layout slow-access control removes these differences completely. These are retained as timing-dependent differences, not hidden behind a raw-state identity claim.

The 9,600-frame same-layout slow-access control matches all frame video/audio hashes and sample counts, all transfer event counts, and all 3,344 normalized object/OAM/camera/slot updates from the original. Raw saved control banks can differ because code executes in an equivalent high mirror.

## Transfer difference investigated

One blank transition changes six raw transfer values because a saved return-bank byte at WRAM $0120 is read as $01 versus $81 by HDMA. Two writes reach BG3 registers $2111/$2109. This is a real transfer-value difference, not merely a hash-address artifact.

A targeted trace proved masking for the slow control and separately for actual v5. In v5 both writes occur under forced blank with BG3 disabled at frame 2,946, scanline 112. Identical transfers restore the relevant registers on scanline 113. Display enables at frame 2,978 and first nonblack output is frame 2,980. The focused 150-frame v5 replay matches cold-run video/audio, final WRAM and serialized state exactly; the first 17 visible frames match the original with the expected three-frame timing offset. See the independent transition report and proof summary.

Cumulative DMA hashes remain different after this event until a logging process restarts. Therefore the number of differing cumulative frame hashes is not a number of independently incorrect transfers.

## Normal controls and observer checks

A 5,400-frame cold-start/controller route covers starting from the title, ordinary stage-one play, death, map/blank transition, and visible restored Arthur at the stage-one start with the remaining count decreasing from 1 to 0. The last 600 frames of this route are an idle continuation after revival and complete normally. Separate 600-frame input branches cover movement/attack/jump and pause/unpause; pause produces zero updates for the first 300 frames and 300 updates for the next 300.

Final-ROM observer-disabled cold boot and the observed run have identical full WRAM, screenshot and serialized state at frame 600. Minimum observed arithmetic result-read delays are 82 master clocks for multiplication and 138 for division; the original explicit wait instructions are unchanged.

## Continuous confirmation and serialization accounting

Strict save-state synchronization can emit a few additional audio samples at some boundaries. These advances are recorded rather than treated as zero. A dedicated continuous runner keeps the same one-CPU, nice-10 and 2 GiB limits, with an explicitly bounded 600-second wall/CPU cap for uninterrupted verification.

The selected ROM completed 14,400 frames without intermediate serialization. Every frame video hash, all 4,356 raw object/OAM/camera/slot updates and their frame positions, and the final full WRAM/screenshot/serialized state match the chunked run exactly. Thus the measured update-gap improvement is not produced by chunk boundaries. Separate uninterrupted original and slow-control runs verify the full audio stream as well; see continuous-validation.json for the exact results and resource records.

## SA-1 selection and limits

The implemented SA-1 research kernels and guarded live bridge are retained separately. Transfer-inclusive light-scene costs did not justify the isolated speedup, and HDMA6 use forces safe S-CPU fallback throughout the measured heavy second demo. The completed live prototype has five non-update frames there, versus three for final FastROM. No SA-1 prototype is included in the personal distribution. See SA1_SELECTION.md and sa1-live-summary.json.

These are finite tests in the pinned bsnes-based environment with normal CPU/coprocessor speed and rendering/audio enabled. They are not a full-stage playthrough or a physical-hardware certification. The final ROM is a normal-play build, not a scene-restricted validation ROM. Previously timed-out research jobs remain failed resource records and are excluded from passing evidence.

## Distribution and repository boundary

The personal ZIP contains the modified ROM, IPS patch, source-hash-guarded builder, Japanese instructions, validation summary and checksums. The original ROM is not included. GitHub stores only source, aggregate results and reports; no ROM, private raw WRAM dump or owner upload is published there. CI configuration is unchanged.

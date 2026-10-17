# B-3 representative boss validation

## Scope and result

Ordinary controller input, save/reload and retry only. No RAM, ROM or savestate edits. The selected original-ROM checkpoint route spans 7,671 frames from the supplied B-3 entry through Slogra defeat, ascent to the Gaibon room and active Gaibon combat. Full chain inputs and SHA-256 values are in `b3-boss-route-provenance.json`.

- Slogra defeat is verified in original and FastROM from the same pre-finishing source: attack at frame122, boss object disappears at235, playerHP remains7, final PPM hashes match.
- The long finishing replay's control build misses the attack, dies, and restarts B-3 normally. The associated71,336APU writes and18busy NMIs belong to that death/restart path. They are not evidence of state corruption. See `b3-slogra-finishing-outcomes.json`.
- A shared checkpoint two frames before the killing hit confirms ordinary defeat and disappearance in **all three builds**, with video/OAM/APU command equality for240frames.
- The Slogra→Gaibon room transition is verified in all three builds. Room63→64 at frame52; gameplay resumes at140; HP7 persists. Video/OAM/APU commands match for300frames.
- Active Gaibon combat is verified for360frames in all three builds. All reduce its bar16→14 and survive. Original/control end with3HP; FastROM with5HP. This sample branches with timing-dependent PRNG differences and is not bit-exact.
- Gaibon defeat and Death were not tested. All-three-boss completion is outside this representative-test completion condition.

## Comparisons

| Sample | Frames | Original/control/fast normal,busy | Video differences control/fast | OAM differences control/fast | APU commands |
|---|---:|---|---:|---:|---|
| Slogra killing hit and disappearance |240|240,0 /240,0 /240,0|0 /0|0 /0|all equal,3writes|
| Slogra→Gaibon transition |300|258,15 /258,15 /258,15|0 /0|0 /0|all equal,0writes|
| Gaibon combat |360|360,0 /360,0 /360,0|80 /317|318 /318|original36writes;control/fast35;commands differ|

High-ROM execution outside the intended OAM code is0 for every build in these three samples. FastROM OAM clocks:11,853,340 vs13,829,754 original in the killing sample;9,590,006 vs11,200,866 in the transition. The Gaibon combat OAM totals do not measure exactly the same workload after gameplay divergence.

Detailed machine-readable results:
- `b3-slogra-killshort-comparison.json`, `b3-slogra-killshort-outcomes.json`
- `b3-gaibon-transition-comparison.json`, `b3-gaibon-outcomes.json`
- `b3-gaibon-combat-compare-comparison.json`, `b3-gaibon-combat-divergence.json`

## Timing-dependent RNG diagnosis

`b3-slogra-divergence-diagnosis.json` contains deterministic original rerun evidence, explicitMEMSEL=0 versus unchanged-MEMSEL evidence, firstRAM/OAM/video/APU differences, traced code and instruction profile results. The original rerun is byte-identical in lowRAM, AV, OAM, APU trace, finalWRAM, state andPPM.

The main idle loop repeatedly calls the PRNG at008189, updatingE6/E8/EA. Different available CPU time advances the PRNG differently, including the timing-overhead control. In a30-frame shared-state profile, idle PRNG calls are2,942 original,2,948 control,3,322 FastROM. A traced consumer randomizes spawned particle position and velocity. Later gameplay differences can affect boss encounters and identical-input survival.

The Gaibon sample independently begins with PRNG differences before OAM/video differences: control first game-global difference at frame10, FastROM at frame0; firstOAM ordinal42, firstvideo frame43 for both. Control's player position and both HP values match original throughout360frames. FastROM first HP difference isframe95. APU timing-only versus command differences are recorded separately.

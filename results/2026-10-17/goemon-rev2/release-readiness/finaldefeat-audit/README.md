# Final defeat to rooftop conversation:900-frame audit

Read-only source/control/Fast runs from common stage9-finalcycle14align and baitmirrorhit input. No new execution, ROM changes or shared-repository edits.

Source/control all AV fields match. Source/Fast video,DMA,selected states and counters match over all900 frames. Both follow state10→17 at502,7 at561,8 at604,9 at607,10 at640. Both finish855 normal NMIs,45 busy and762 play dispatches. All45 busy branches are in transition states17/7 with flag1, and11 cross-frame NMIs occur in each. No differing skipped-update trajectory was found.

Main object-containing lowRAM$0320–1BFF matches throughout900 frames. Excluding RNG$0094–95 and upper stack vicinity, first remaining lowRAM difference is scratch$0010 at542. Thus full lowRAM equality is not claimed.

APU raw writes34071/33733 normalize to1369/1370 operations. Alignment has multiple insertion/deletion/replacement regions during upload frames561–590; net count difference1 is not one edit. Filtering$2140/$2141 yields identical value sequences. Some alignment groups include these ports alongside neighboring paired writes, so the whole edit list must not be described as exclusively2142/2143 substitutions. The pattern is consistent with transfer-boundary/repetition variation but is not an accepted-write trace.

Final APURAM64KiB is byte-identical. DSP registers differ at one address, recorded in results.json. APURAM uses the previously audited synchronized115.1 plain-LOROM layout: final DSP block82568 bytes, APURAM offset205044. Source fingerprints and hashes are retained. Identical final APURAM does not prove the complete accepted-write history or audible equality. Audio sample/hash differs from49; no listening was performed.

The candidate rooftop scene is parent-visually confirmed, and exact per-frame video equality establishes that this compared source window renders the same outputs. The result is bounded to this shared-state test and does not replace global regression or independent cold-boot checks.

analyze.py and results.json reproduce comparisons and provenance; no ROM/APURAM payload is exported.

## DSP register$49 interpretation

Pinned local SPC_DSP.h defines OUTX at voice offset$09. SPC_DSP.cpp assigns voice[i] a register base i*$10, so$49 is voice index4 (zero-based, fifth voice) OUTX. The implementation forms envelope-scaled t_output, buffers its upper byte in V6, then writes OUTX in V8. Thus the sole register difference is a time-dependent buffered output-sample observation, not a pitch/instrument-control difference. This is consistent with sampling a different output phase; it does not establish audible equality or prove all phase differences harmless. Source locations and fingerprints are retained in results.json.

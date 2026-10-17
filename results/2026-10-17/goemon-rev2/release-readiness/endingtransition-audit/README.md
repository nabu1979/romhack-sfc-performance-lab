# Rooftop conversation to ending title:2400-frame audit

Read-only source/control/Fast comparison from shared stage9-finalroofwait.state with no input. No emulator execution, ROM modification or shared-repository edits by this audit.

Source/control all AV fields match. Source/Fast video,DMA,selected state and update counters match over2400 frames. Both change state10→27 at1577, ending normalNMI2381,busy4,play1578. All four busy branches are in state27 with flag1; each records one long cross-frame NMI. These are ending-transition observations, not ordinary gameplay slowdown evidence.

Main object-containing lowRAM$0320–1BFF matches throughout. Excluding RNG$0094–95 and upper stack vicinity, the only differing frame is1592, address$1C06. This isolated scratch/context difference does not appear in video/DMA output; whole-RAM equality is not claimed.

APU raw write counts90515/90405 differ, but all3532 normalized operation values match. Some operation frame labels differ, so accepted timing is not established. Final APURAM64KiB is identical. DSP register$09 alone differs: local SPC_DSP identifies it as voice index0 OUTX, the buffered upper byte of envelope-scaled output, consistent with output-phase sampling rather than an instrument/pitch-control difference. This does not prove audible equality.

Audio sample/hash first differs at195, with sample-count differences on488 frames and cumulative-hash differences on2205. No listening occurred. The synchronized115.1 plain-LOROM final-state APURAM layout and source hashes are retained in results.json.

analyze.py reproduces this bounded shared-state audit from existing files. No accepted-write-history, full-regression, or independent cold-boot pass is asserted; no ROM/APURAM payload is exported.

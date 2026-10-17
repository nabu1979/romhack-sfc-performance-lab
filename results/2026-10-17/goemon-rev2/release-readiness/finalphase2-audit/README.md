# Final-boss phase2:400-frame read-only audit

Existing source/control/Fast runs share stage9-finalbaitwait20.state and baitquickhitretreat input, with MEMSEL0/0/1. No additional emulator execution, ROM edit, or shared-repository change.

Source/control all AV fields match. Source/Fast video,DMA events/hash,mode,state,scene and selected logical counters match throughout400 frames. Both stay mode6/state10 with400 normal/play dispatches and zero busy. No cross-frame NMI is recorded. No new gameplay divergence was found in this bounded window.

Captured lowRAM$0000–1DFF matches in all400 frames after excluding$0094–95, the previously identified time-dependent random accumulator. Upper stack vicinity is outside that comparison; this is not whole-machine-state equality.

All three traces contain7 raw APU writes and5 normalized operations. Address/value sequences match, and normalized operation frame labels match. Raw write master-cycle timings are not claimed equal.

The remaining AV differences are cumulative audio sample count and audio hash, first at38 (sample-count difference on127 frames, hash difference on362). Exact PCM/callback alignment can differ despite equal command values. This is neither an audible defect finding nor proof of audible equality; no listening or accepted-write-history validation occurred.

analyze.py reproduces the summary and hashes from existing files. results.json includes all AV comparisons, NMI counts/costs, matching checks and input provenance. The evidence is limited to this shared-state window; it does not certify complete regression or independent cold boot.

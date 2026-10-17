# Mid-credits:2400-frame audit

Read-only existing source/control/Fast runs from shared stage9-endingstart.state with no input. No new execution, ROM changes or shared-repository edits.

Source/control all AV fields match. Source/Fast video,DMA and selected state/update counters match throughout2400 frames. All remain mode6/state27 with2400 normal NMIs, zero busy and zero ordinary-play dispatch. No cross-frame NMI occurs. This is credits playback, not gameplay slowdown evidence.

Captured lowRAM$0000–1DFF matches throughout after excluding known time-dependent RNG$0094–95; upper stack vicinity is outside this comparison. Main object-containing region$0320–1BFF also matches throughout.

No CPU-to-APU write is recorded in any run during this window (raw and normalized counts0). Music already active in the shared state continues autonomously. Final APURAM64KiB and all128 DSP registers match exactly, using the audited synchronized115.1 plain-LOROM final-state layout.

Cumulative audio sample count and hash differ only at frame2086 and match again at2087. This transient mismatch is consistent with slightly different callback/sample batching at a video-frame boundary, rather than a lasting cumulative stream difference. No listening, perceptual equivalence or accepted-write-history pass is asserted. Exact boundary counters are recorded in results.json.

analyze.py reproduces the read-only summary and source/input fingerprints. This bounded shared-state comparison is not a whole-release or independent cold-boot certification. No ROM/APURAM payload is included.

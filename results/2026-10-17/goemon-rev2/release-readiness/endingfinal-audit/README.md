# Credits to final ending image:2400-frame audit

Read-only existing source/control/Fast runs from shared stage9-endingcredits1.state with no input. No replay, ROM changes or shared-repository edits.

Source/control all AV fields match. Source/Fast stay mode6/state27, ordinary-play dispatch0 throughout. Final normalNMI counts2371/2372 and busy5/4 reflect a one-frame ending-transition saving, not gameplay FPS evidence.

NMI started1024 completes source1052 after10021496 master clocks versus Fast1051 after10002734. A second crossed NMI shifts from source1058→1059 to Fast1057→1058. DMA cumulative progress first differs1032 during the long transfer (1192740 versus1192744 events), then event counts rejoin1033. Logical counters first differ1052. OAM$0100–031F remains identical throughout; main lowRAM$0320–1BFF first differs1052. Earlier masked lowRAM scratch/context differences begin1025. These observations fit in-flight transition execution differences, not prior gameplay-object divergence.

Video differs on32 frames between1055 and1115. Every differing Fast frame exactly equals the next source frame (32/32). Final video hashes are identical:5413260481354275491. Parent visually confirmed the candidate final ending image; this equality establishes the same final raster in source. This bounded result does not certify unrelated paths.

APU raw100 writes and75 normalized operations have identical values and normalized frame labels. Final APURAM64KiB is identical under the audited synchronized115.1 plain-LOROM layout. DSP register$49 alone differs, identified by pinned SPC_DSP source as voice index4 (fifth voice) OUTX, a buffered output-sample value; no audible-equivalence conclusion follows. Audio sample/hash differs on only2 frames, beginning715. No listening or accepted-write-history test was performed.

analyze.py reproduces comparisons, alignment, cross-frame timings and hashes. results.json retains input/source provenance without ROM/APURAM payload. The shift analysis applies to these observed32 differences and does not claim universal behavior equivalence.

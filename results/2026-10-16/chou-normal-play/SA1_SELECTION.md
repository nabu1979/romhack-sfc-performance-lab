# Why the delivered Chou Makai-Mura build uses FastROM

The owner’s goal is a normally playable ROM with original content and fewer slowdowns, not a particular coprocessor label. The final distribution uses the bounded FastROM v5 image. No SA-1 prototype is included in the distribution.

## Work completed on the alternative

The combined cull/OAM isolated SA-1 kernel matched 30 original natural cases, including complete OAM output and normalized non-stack memory. Mean isolated clocks fell from 80,204 to 25,470, but this excluded all transfers and interrupt integration.

A guarded, live OAM-only bridge was then implemented. It preserves the S-CPU publication path, copies a bounded closure of inputs/outputs, leaves interrupts enabled, and conditionally borrows DMA6. A first shadow-update race was found by independent review and replaced with a monotonic ever-enabled HDMA latch. A sprite-address lower-bound guard prevents aliasing translated list pointers. Descriptor generation passed 30 natural and 21 synthetic actual-emulator cases; seven added guard boundary cases passed too. The guarded reference covers all 30 natural cases.

## Transfer-inclusive results

In the initial live 600-frame control comparison, all 97 OAM jobs completed and complete frame video/audio matched the equivalent non-offload SA-1 image. Mean total bridge cost was about 72,988 master clocks versus 67,806 for S-CPU. An isolated kernel speedup therefore did not establish a gameplay improvement.

Across the first 1,137 v3 jobs, mean bridge cost was 54,347 versus 48,862 for the FastROM OAM path. An empty-job fallback and sparse count/list copying were explored in v4. In a matched 150-frame stage-one continuation, v4 reduced mean bridge cost from 45,906 to 41,492 clocks, with all game updates, OAM, video and audio matching v3. The corresponding FastROM path was about 36,000 clocks. No claim of a whole-game average is made from these intervals.

Most importantly, the heavier second attract demo enables HDMA6. The safe admission guard consequently falls back for every observed job there. By frame 8,400 the bridge had 4,378 accepted earlier jobs and 1,728 fallback jobs, with an ever-enabled mask of $FA. In frames 7,350–8,399 all 1,048 OAM jobs stayed on S-CPU. Their extra bridge overhead averaged about 1,478 clocks per job. The current SA-1 design therefore provides no acceleration in the measured heavy demo.

A separate header-count profitability pre-pass was considered but not added. Its estimated cost can consume the modest selective gains, and a sprite-count threshold cannot guarantee profitability under clipping and skipped frames. Safe sparse copying is correct but not universally faster for dense lists. Using a different transfer channel or a larger relocation would require additional ownership/mapping/phase work; those are research directions, not properties of the released ROM.

## Decision

FastROM v5 has simpler unchanged game data/mapping and a measured reduction from 25 to 3 non-update frames in the second attract sequence, with identical logical object updates. The SA-1 prototype is retained as research evidence rather than being mislabeled as an optimized playable release. Its finite tests do not certify all mapping cases or every interrupt phase.

The completed 9,600-frame v3 run confirms the selection: both demo sequences retain the original normalized object updates, but the second has five non-update frames, versus three in final FastROM v5. There are 4,378 accepted jobs and 2,665 fallbacks overall. The observer records 107 IRQ entries during bridge execution and zero NMI entries during bridge execution; therefore a live NMI-overlap stress claim would be unsupported. See sa1-live-summary.json. These counts come from the serialized-chunk research run; continuous final-ROM confirmation is recorded separately.

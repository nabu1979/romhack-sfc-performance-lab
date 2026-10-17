# Boss upper checkpoint: pre-overrun divergence audit

Read-only inspection of existing600-frame runs, using shared candidate-derived checkpoint and MEMSEL0/0/1. No execution or ROM modification.

Source/control lowRAM, APU trace, NMI trace, branches, and final state are byte-identical. Source/Fast video and DMA match through frame136. Excluding$0094–95 (known time-dependent RNG accumulator) and$1E00–1FFF (stack/scratch vicinity), captured lowRAM matches through frame135. No earlier enemy/object divergence is visible in the recorded lowRAM.

At frame136's end, the first remaining differences are low scratch addresses, $003C, $004C/$004E, and$00FC; OAM$0100–031F and region$0320–1DFF still match. Source$003C=1, Fast=0. Source NMI started136 and completes137 after367218 master clocks; Fast completes136 after344314. At137 source takes the busy branch while Fast dispatches ordinary gameplay in mode6/state10. This directly supports saving a genuine ordinary-play overrun, distinct from earlier transition-state or prior-enemy-RNG-divergence cases. The initial timing observation does not certify the whole run.

One-frame-shift comparison of Fast137–598 against source138–599 yields39/462 exact video matches; first mismatch at156. Consequently later video/gameplay equivalence remains unproven. The comparison uses fixed-frame inputs and divergent execution/RNG phases; this audit does not assign every later mismatch to a benign cause.

APU raw write counts are39/39 and normalized commands25/25, with identical normalized values. All writes target$2140. Equal command sequences do not establish accepted timing or audible equality; no listening was performed.

results.json contains exact first-difference regions, NMI timings, hashes, and limits. analyze.py reproduces this summary from existing local data and emits no ROM payload.

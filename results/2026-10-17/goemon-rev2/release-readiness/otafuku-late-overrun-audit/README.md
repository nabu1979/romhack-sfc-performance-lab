# Late Otafuku defeat-window audit

Read-only existing900-frame source/control/Fast outputs. No replay or ROM edits.

Main object-containing lowRAM$0320–1BFF matches through104. Source NMI104 crosses into105 in370344 master clocks; Fast completes104 in355386. At105 source takes busy while Fast executes another ordinary-play update, directly accounting for first video/DMA/counter divergence. Earlier OAM/scratch snapshots differ from24, but there is no earlier main-object or video/DMA divergence; these snapshots must not be called complete RAM equality.

APU normalized commands number55/56. The first timing difference is operation7, same command$2140=$34 at source147/Fast146. The first value-order difference is operation16: source$2140=$09 at300 versus Fast$2140=$0E at301. Both occur after the105 execution divergence. They are consistent with later event/timing divergence but accepted timing and exact sound-event semantics are not proven.

Source remains mode6/state10 throughout900 frames, ending854 ordinary-play dispatches and46 busy. Fast enters state17 at878, ending838 play dispatches and41 busy. Source has no recorded transition into a death state during this window; final screenshot still shows the battle scene, player at the left edge, projectiles and boss-associated shapes. It should be described as continued ordinary battle in this finite window, not a failed/dead run. Separate continued gameplay is needed to establish its subsequent completion. Fast's17 transition is the parent-confirmed defeat transition.

source/control equality, first-region differences, exact timings and hashes are reproduced by analyze.py/results.json. No full-regression or audible-equivalence pass is asserted. Exclude private screenshot files from ROM-free publication.

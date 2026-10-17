# Final boss arrow-reflection window

Read-only600-frame source/control/Fast comparison from shared candidate state stage9-finalcoinreflect with attackstill input. No replay or ROM edits.

Main object-containing lowRAM$0320–1BFF matches through130. Source NMI130 crosses into131 with366580 master clocks; Fast completes130 with351752. Source takes busy at131 while Fast proceeds with ordinary mode6/state10 gameplay. This directly supports the initial video/DMA/update divergence as overrun saving, with no earlier main-object divergence detected.

OAM/scratch snapshots first differ at10, but video/DMA/update counters remain identical until131. These early partial-execution snapshots must not be called complete RAM equivalence; all semantic roles were not audited.

Normalized APU counts42/45 differ later. The first command-time difference is index10, same$2140=$14 at source151/Fast150. Values match through index20; index21 differs: source$2140=$16 at271 versus Fast$2140=$39 at300. Both differences occur after the overrun saving. Later fixed-frame gameplay is not event-aligned; no audible or accepted-write equivalence is established and no blanket harmlessness/release pass is claimed.

results.json contains exact counters, source/control checks, first differences, input hashes and limitations. analyze.py reproduces results by reading existing files only. No ROM payload is included.

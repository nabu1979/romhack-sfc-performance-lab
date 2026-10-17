# Otafuku matched-window diagnosis

Read-only existing1200-frame source/control/Fast runs. No replay or ROM modification. Shared candidate checkpoint and fixed-frame inputs do not guarantee equivalent later events after execution diverges.

## First video/update divergence

Video,DMA,and selected update counters first diverge at304. The source NMI started303 crosses into304 with374726 master clocks; Fast completes303 with356832. Source then takes busy while Fast executes another ordinary mode6/state10 update. This is a directly observed overrun saving.

Main object-containing lowRAM$0320–1BFF, including$0560–151F, is identical through303. No prior enemy-object random branch is visible there. However full lowRAM is not identical: besides RNG$0094–95 and upper stack vicinity, low scratch first differs at135 and$1Cxx differs transiently at137,139,141,143,145,148,150. Both runs have matching busy counters during that earlier multi-frame work. Their complete scratch-context semantics are not established. OAM first differs at the end of303, while source's NMI is still in flight; video output differs304.

## Audio and later outcomes

The audio hash difference at4 is cumulative sample-level output, not the first command-value mismatch. Normalized APU operations0–31 match including frame times. Index32 has the same$2140=$81 value at source149/Fast148, before visual divergence. Thus not every audio timing difference can be explained by post304 gameplay.

Normalized values match through index61. The first value-order mismatch at index62 occurs after gameplay divergence: source next issues$2140=$0E at477, while Fast issues$2140=$06 at475 (and$0E at477). This is consistent with changed event ordering after the overrun saving, but command meanings and accepted-write timing have not been fully mapped; it does not prove harmlessness or an audio bug.

By the endpoint source has1151 normal updates,49 busy,1141 play dispatch; Fast1159 normal,41 busy,1159 play dispatch. Source enters state24 at1189; Fast remains state10. The trajectories therefore cannot be treated as identical events. Exact interpretation of state24 as a damage/death outcome requires separate game-state evidence. No audible or global regression pass is claimed.

results.json records source/control checks, ranges, NMI data, command examples and hashes. analyze.py reproduces the read-only summary without exporting ROM or transfer payloads.

# Lantern defeat: first visual divergence

Read-only audit of existing1200-frame runs. No replay or ROM modification.

Through frame537, lowRAM$0000–1DFF matches except$0094–95 (known time-dependent random accumulator). At frame538 exactly two other bytes differ: object X$0A48 is133/197; corresponding OAM X byte$0138 is125/189. Both differences are64 pixels. Both objects are freshly allocated in the same slot, type$01EC, with otherwise matching fields. At this point gameplay counters remain identical. Video/DMAhash first diverge next frame539; update counters/DMAevent count do not differ until937.

## Static random-effect explanation

The original ROM's single immediate load of object type$01EC occurs at$06:B02F. The preceding code loads base-object coordinates via$15C0, selects($0094 &7)*4, looks up paired coordinate offsets at$EBE5/$EBE7, adds them to the base coordinates (with a vertical adjustment), then calls known spawn routine$06:C502 with$0018/$001A parameters. The selector code and bank01 coordinate table are byte-identical in source/control/Fast; hashes are recorded without ROM bytes.

At end-frame537, seeds are source$6F32 and Fast$BE61, selecting indices2 and1. The bank01 table entries have X offsets-32 and+32. Both base objects at$10A0 have X165. Predicted spawned X therefore equals133/197, precisely matching frame538. This is strong static/data correspondence for a random effect-position difference, rather than initial sprite data corruption or an earlier gameplay-update mismatch. No new dynamic execution trace of this code was captured, so the bank context and seed-read timing are not independently traced here.

Existing frame599 screenshot shows several smoke/explosion-like effects around the lantern boss. Combined with newly spawned type$01EC and unchanged other fields, the evidence supports defeat/explosion-effect positioning. It is not a complete semantic map of that object ID and not a proof of all subsequent behavior.

Both runs enter transition state17 at810, then7 at867,8 at894,9 at924. State10 returns source958/Fast957. The later one-update transition difference is separate from the earlier random visual difference. APU304 raw writes and205 normalized operations have identical value sequences; timings/listening/accepted-history equality are not asserted.

analyze.py and results.json reproduce the read-only metrics and predictions. The private subdirectory contains screenshots converted from existing frame599 PPMs; exclude that subdirectory from ROM-free publication. No ROM payload is included in the text/JSON/script deliverables.

## Parent-provided540-frame visual cross-check

Parent separately captured540-frame source/Fast prefixes and visually confirmed zero boss HP, red flashing boss and a small white defeat/explosion effect whose horizontal separation matches64 game-coordinate pixels. This worker read back both replay outputs: all540 AV rows/fields and the entire540-frame lowRAM prefixes exactly match the original1200-frame runs. This strengthens the effect-position interpretation; it does not add a dynamic instruction trace or certify the later run.

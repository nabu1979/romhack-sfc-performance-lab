# Gradius III JP: stage 2 bubble correction (Fix4)

Final ROM SHA-256: `90556d1ad55a6a74338810bdc8b3705fc897edcfec3ea80a38043016abb30dd6`. Only 276 bytes differ from Fix3, including checksums. Final regression completed on the exact release ROM.

## Reproduction and cause

The exact delivered Fix3 ROM was recovered from the existing owner-private archive and rebuilt identically (SHA-256 `72a72f8bae939941e367ab6b291055dfb5f9eeb49e233adc96c0177edca8ee35`). Its previous stage-2 coverage ended after 863 updates, before the reported bubble area. A new boot, weapon selection, normal shots and stage-1 boss defeat reproduced the report. Test-only player death inhibition was used during traversal; neither boss HP, clear events, stage numbers nor script timers were written by the host.

At stage-2 timer `$128A = 1216`, type38 executed the unrelocated indirect jump at `$02:977D`. Execution escaped to `$22:0000` and gameplay stopped. The upper and lower animated blue boundaries were also absent. These were separate relocation omissions: bubble objects retained RAM/control references, while the animated background queued DMA into old WRAM and carried old source-bank bytes.

## Narrow changes

- Review type37/38 common handlers and their type39 descendant, retaining ROM reads and translating only typed RAM/control references.
- Include the later type36 ancestor, which the stage script spawns at timers 2272 and 2672, and its exact M16 DMA source-bank constructor.
- Relocate all six animation queue writes to BW-RAM.
- At `$00:9FCB`, use a 26-byte adapter to translate only source-bank bytes `$7E/$7F` to `$40/$41`. Preserve the high length byte, status and stack; all other bank values remain unchanged. Test all 65,536 input words and boundary status values.
- Repair the one later type42 initialization call at `$02:8584`; the original helper itself remains structurally unchanged. This was found by the execution guard even though gameplay still advanced.
- Include the immediate stage-2 boss closure (types54,89,88,8C,8A,8B), its six DMA queue stores, and the separate SCPU type4 boss animation producer. Preserve ROM bank07 reads. Translate its RAM bank word atA05C to41 and its queue toBW-RAM.
- Repair narrowly reviewed high-score BCD comparison/update references that the longer traversal exercises.
- Extend the observer's SA-1 executable allowance only to `[319400,31941A)`, with M16/X16, DBR01 and DP6000 checks at both CPU entries. Continue normal memory auditing inside the helper.

SA-1 execution remains enabled. No objects, rendering layers or animation events are deleted to avoid the fault. The production ROM contains no test assistance.

## Evidence discipline

Cross-version save states were used only for named causal diagnostics. Acceptance must use a new boot of the final ROM and its own state chain. Raw ROMs, firmware, save states, screenshots and traces remain private. The repository contains code, typed reviews, tests and aggregated observations only.

The bubble observation frontend reads scroll registers, existing object slots, animation RAM and VRAM. Enemy objects are specifically slots `$08C0` through `$11C0`, step `$40`; higher RAM is not an object array. The background animation removal event occurs at timer 3624, before the next boss-entry event at 3632. Removing the animation task alone does not establish that its last picture disappeared from VRAM.

## Verified final-ROM results

- An independent new boot, ready-menu selection and normal-shot stage-1 boss defeat pass the existing transition checker, including 863 advancing stage-2 updates. Earlier traversal uses explicitly labelled fast observation; the boss boundary and later stage-2 checks use full effective-address auditing.
- Continue that same final-ROM chain for 6,400 physical frames / 6,400 completed updates. All six segments pass full address audits and execution, mixed-context, publication and DMA consistency guards. Types36–39, including both later large-bubble events and their descendants, execute without escapes.
- End at stage timer3631 with script cursorBE00, the 16-byte animation slot zero, no bubble types in the enemy slots, and continued gameplay updates. This deliberately ends before the next boss event3632. The bubble-only terminal assertion is separate from the additional boss test below.
- Independently boot and traverse the original ROM. Inspect both original and final ROM at matching timers1500 and3624: upper/lower animated blue boundaries and split green bubbles are present in the field; boundary bands and bubbles are absent at the removal event. The removal snapshots both have cursorBE00 and cleared animation slots. Scroll values advance throughout. Source and SA-1 runs have different timing/input phases, so scores, player effects and object positions may differ; no whole-frame equality is claimed.
- Repeat all 38 menu checks from each ROM's own naturally reached ready-menu state. Logical sequence and confirmed equipment match the original; 5,149 audited contexts have no unexpected accesses. An initial test invocation omitted the required menu-entry prelude and failed for both ROMs; it is preserved as an invalid harness invocation, not counted as a game regression.
- Compare the final bubble observer against the standard assisted observer for120 identical frames from the same own-ROM state. Serialized state, both RAM dumps, image, scene/gameplay/menu logs and audio samples/hash/energy match exactly. The extra observer is read-only except for the same explicitly enabled D4-only test assistance.
- Continue the final own-ROM chain for2,400 full-audit frames through the boss. Observe vulnerable HP5→4→3→2→1, the normal damage death-effect transition, and natural stage-3 entry at frame1454. The remaining946 video frames advance in stage3. All address/execution/publication/VRAM guards pass. Original-ROM normal-shot control also reaches stage3. The final boss image has the original curved left edge; an intermediate candidate with stale SCPU animation data was rejected for its vertical corrupted tile strip.
- 236 tests pass with zero skips. Source/helper occupancy, all bank-word values, strict observer boundaries and negative guard tests are included. The final ROM rebuilds deterministically; a clean-source BPS roundtrip reproduces its exact bytes.

Final-ROM demo rotation passed 45,600 frames across 38 fully audited segments, including 855 wrapped second-cycle updates. Normalized lifecycle results match the historical Fix3 regression; this is not a new equal-update original-ROM demo comparison.

## Reproduction

Use `tools/run_fix3_stage_regression.py` with the final ROM to create a new own-ROM chain. Then `tools/run_bubble_regression.py --rom ROM --ipl IPL --probe BUBBLE_PROBE --fresh-chain CHAIN_DIRECTORY --output NEW_DIRECTORY` reproduces the bounded six-segment continuation and terminal assertions. `tools/build_optimized_validation_core.py --frontend bubble` includes the extra read-only observer; production and assisted frontends remain separate. The prepared core roots and private source/firmware are prerequisites, not downloaded by these scripts.

`tools/run_stage2_boss_regression.py` continues a successful bubble-chain directory through the bounded additional boss/transition check.

`tools/run_demo_regression.py` runs the unattended45,600-frame check in38 bounded full-audit segments. Menu inputs require the ready-menu start contract in `inputs/menu-full-navigation-intent.json`; do not apply them directly at reset.

## Scope and use

Use the new SFC with a clean reset/title start. Do not use Fix3/Fix2 save states for acceptance or ordinary first testing. Cross-version state experiments above are causal diagnostics only. No ROM, BPS, firmware or raw state/trace/image is published to GitHub; the archive is owner-private and old versions are preserved.

Finite emulator validation is not whole-game or hardware certification. Assisted traversal is not an unassisted complete playthrough. Later stage-3 gameplay beyond the observed entry window, later stages, every weapon combination, two-player mode and hardware behavior are outside this validation window.

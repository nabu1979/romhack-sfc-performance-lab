# Gradius III JP: fixed-option parent lookup (Fix5)

Final ROM SHA-256: b8e44c69c233acff5d0f39795507abad3acdeb5b05786e4ee124247c0294b0c8.
All finite regressions below completed on this exact ROM.

## Reproduction and narrowly bounded cause

The report concerns four fixed options, two above and two below the player, with the outer pair moving far away after full equipment. Fresh boots of delivered Fix4 and the original ROM select EDIT category 3, choice 2 (zero-based): logical $1510=2 becomes equipment $C0=4. The source menu table at $01:A3A5 is [1,2,4,3]. The subsequent category is the shield, not the option.

Both inner options correctly link to the player at $0200. Original outer options link to the inner options at $0240/$0280. Fix4 instead links both outer options to $0340, the shield slot. Their behavior therefore depends on the shield's coordinates and whether that slot is active. A fresh shield-1 reproduction also observes coordinates near signed -2/-4 during creation, far from the player at 128/128. With shield 2, the erroneous outer options can overlap the inner pair rather than remain far away.

Two absolute-indexed reads in the fixed-option initialization handler were omitted from relocation:

- $00:DCA1: LDA $0010,Y reads the candidate parent's type.
- $00:DCA6: LDA $0036,Y reads its ordinal.

Both operands must add $6000 in the resident SCPU and SA-1 copies. Without that adjustment, the search reads stale original WRAM and falls through to $0340. Inner ordinals 0 and 1 bypass the search; only outer ordinals 2 and 3 expose it. Logical object indices, ROM tables, arithmetic and control flow remain unchanged.

The change is four operand bytes plus eight checksum bytes relative to Fix4, 12 bytes total. No new helper or observer exception is needed, and SA-1 acceleration remains enabled. Static review covers all 33 typed reference sites across the four option handlers; these are the only missing references within those bounded spans.

## Full equipment versus ordinary acquisition

The source pause-code table contains Up, Up, Down, Down, L, R, L, R, B, A. The shorter reported Up, Down, L, R, L, R, B, A sequence does not grant equipment in either the original or Fix4 under a clean pause-code state. The tests preserve this distinction instead of silently treating the shorter sequence as successful.

Successful full equipment calls the same $00:D98F → $00:E5C5 allocator used by an ordinary OPTION purchase at $00:D984. The parent lookup runs afterward in the common fixed-option handler. Thus the defect is not a cheat-specific positioning rule.

Normal acquisition uses real red capsules and the configured power-up button when the meter reaches OPTION. The optional test controller reads object positions and selects only direction, firing and power-up buttons. It does not spawn capsules or write the power meter, option count or coordinates. Separate D4-only player death inhibition is labelled in the results and absent from the production ROM. The original reaches four options after 13,200 observed video frames; Fix4 and Fix5 each reach four after 12,000. All twelve purchases are verified by meter 5→0, a fresh configured power-up press, the captured actual button mask and one added slot. Fix4 reproduces offscreen outer options during ordinary acquisition; Fix5 and the original maintain the correct parent graph. Each run uses the same adaptive controller policy, not an identical fixed button stream.

## Acceptance and regression

Completed focused checks on the exact candidate:

- Own fresh boot, correct fixed-option selection and successful full-equipment input.
- Correct parent graph and stationary offsets: inner (-16,-16)/(−16,+16), outer (-24,-32)/(−24,+32), relative to the player.
- Both shield types 1 and 2, plus a 1,200-frame up/down/left/right movement sequence for each, with full effective-address audits and unchanged execution/publication/DMA guards.
- Original/final screenshots show the four distinct positions. Whole-frame equality is not claimed: rendering, projectiles and input phases differ with execution speed.
- Static negative tests detect either missing operand; ordinal selection, reused slots and independence from all four shield types are covered.

Additional final-ROM checks passed:
- Normal acquisition through four options; original/Fix4/Fix5 control results and full audit records are in fix5-options-review.json.
- Replay 1,200 captured ordinary-controller frames through the read-only observer: exact serialized state, both RAM dumps, image, scene/gameplay/menu/option logs and audio match.
- Compare the read-only option observer with the standard assisted frontend for another 120 frames: state, RAM, image, common logs and audio match.
- New boot through stage-1 boss defeat, 6,400 full-audit bubble frames, 2,400 full-audit stage-2 boss frames, natural stage-3 entry and 946 subsequent video frames.
- The 38-check menu contract matches the retained original-ROM control.
- Unattended demo: 45,600 frames, 38 fully audited segments, four selections and 855 wrapped second-cycle updates. Normalized lifecycle outcomes match Fix4; no new equal-update original-ROM demo comparison is claimed.
- 272 tests pass with zero skips. Deterministic rebuild and clean-source BPS application reproduce the exact release ROM.

The new high-level option orchestration wrappers have unit, CLI and provenance tests. The runtime acceptance above used the same low-level runner and named schedules through recorded private orchestration, rather than an end-to-end invocation of those new wrappers.

## Reproduction tooling

Use the public run_option_regression.py with the exact ROM, matching original/SA-1 manifest, firmware and option observer. It starts from a new boot and creates new evidence directories. The named input schedules are included under inputs/.

run_option_collection.py continues the same ROM's recorded ready gameplay state, verifies its ancestry, and uses the explicit controller-only collector. Its driven-input log can be replayed through the read-only option observer. run_coldboot_trial.py and run_bounded.py retain the assistance/controller flags and input hashes.

The original first setup trial confused the shield and option categories, and an early pause input occurred during loading. Those attempts remain private and are excluded from acceptance. All corrected branches and their metadata identify their own fresh boot and ROM.

## Use and limitations

Start Fix5 with a clean reset/title start. A separate 120-frame cross-version diagnostic confirms that an old Fix4 save retains the already incorrect parent fields under Fix5. This diagnostic is not acceptance evidence; changing the ROM does not reinitialize an existing option object. Do not use Fix4 or earlier states for initial verification.

This is finite emulator validation, not an unassisted whole-game completion or hardware certification. D4-assisted movement/traversal is distinguished from ordinary unassisted play. Later stages, every weapon combination and two-player mode are outside the claimed window.

ROM, BPS, firmware, save states, screenshots and raw traces remain owner-private. GitHub contains authored tools, typed reviews and aggregate results only. Previous releases and evidence are preserved.

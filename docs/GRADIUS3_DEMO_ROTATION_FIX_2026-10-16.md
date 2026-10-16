# Gradius III JP SA-1: repeated attract-demo repair

2026-10-16。Fix1で報告された2種類目のデモ停止を同一ROMで再現し、間接分岐・敵／武器処理・RAM参照・描画転送元の移設漏れを修正した。

最終ROMを新規起動し、4種類のデモが巡回して最初へ戻り、さらに855回のゲーム更新まで進む45,600映像フレームを確認。通常開始、ポーズ、死亡後の復帰、遅いStart操作も確認した。同じ移設配置のSCPU対照と各デモの共通更新および2か所の終了演出が一致し、観測器ON/OFFの3区間も一致した。全ステージ・全武器・2人プレイ・実機の動作保証ではない。

- ROM SHA-256: `c5e5f18fec629aad51e93cd5f21af62db8c20dc17e9bbcb23e50b709eb2b38ad` (4 MiB)
- BPS SHA-256: `e31c1b911079cd322c495be47c2702cae0cabc59973db94bdbeb0bd5283360d6` (17,648 bytes)
- Final probe SHA-256: `fc6db62f7b9883c9c697b53d3f9e9ee1512a8bb6e74ea9c1cf57a79b669cad3e`
- Unit tests: 144 passed, zero skipped; deterministic rebuild and clean-source BPS round trip byte-identical.

## Speed and logical-update controls

Each active row is a600-video-frame window from the same quiescent state, with idle input. The control retains the same migrated memory layout and OAM implementation, and runs main dispatch on SCPU. Values isolate the contribution of SA-1 dispatch; they are not speed ratios against an untouched original ROM or whole-stage averages. Base video cadence is unchanged: the goal is less slowdown, not faster-than-normal game rules.

| Demo selector | Window ending at | SA-1 updates | SCPU updates | Increase | Common updates matched |
|---|---:|---:|---:|---:|---:|
| 1 | 6,600 | 600 | 588 | 2.04% | 588 |
| 2 | 19,800 | 599 | 485 | 23.51% | 485 |
| 3 | 27,000 | 600 | 600 | 0.00% | 600 |
| 3 | 28,200 | 600 | 582 | 3.09% | 582 |
| 0 | 37,200 | 600 | 594 | 1.01% | 594 |

The two longer lifecycle windows are not presented as gameplay speed measurements because they include ranking/logo work after exit. Compared fields are main, phase, substate, internal stage, world timer and object RAM FNV64 over0200..17FF, plus the script-consume sequence. They do not prove whole-machine equivalence.

## Reproduction

The exact delivered Fix1 image (SHA-256 ed61abffd7ea313c1a03567178f1c52acbdd3e58c3b9a0b099764552f4769bbd) freezes on unattended video frame 14,330 (zero-based index 14,329), in the second selected demo, stage index 6. The first incorrect control transfer is cloned instruction 20:E169, an unrelocated indirect jump through scratch address 0000. Its pointer must address migrated scratch 6000. Execution escapes into 20:0000; later corrupt execution is an effect, not another source routine to relocate.

The following 600-video-frame window has no completed game updates or world-timer progress while audio samples continue. The busy-mailbox/video progress detector rejects it. Earlier in this same demo, HUD reads 0350/0346 also access unmigrated RAM.

## Rotation and completion condition

The original unattended selection order is 1 → 2 → 3 → 0 → 1, corresponding to stage indices 2, 6, 4, 0, 2. Selector 004C intentionally survives the attract reset. Script workspace 1C00..1CFF and gameplay workspace 0070..00FF are cleared on entry; global frame counters, settings, score state and other persistent data need not return to byte-identical values.

Completion requires all four selections to enter gameplay, leave through the original lifecycle, complete cleanup/ranking/logo restart, and then return to the first selection with at least 600 distinct advancing gameplay observations. Original script streams and terminators are preserved. An original lifecycle/death exit is distinguished from script exhaustion, and requires matched-control evidence rather than being assumed correct.

## Repair method

Review typed effective addresses and the bounded connected source families:
- HUD equipment fields;
- all 18 explicit weapon-dispatch table targets, connected shared animation/spawn/math helpers and immediate callers;
- the collision family exposed after the original second-demo escape is corrected;
- connected enemy types 3A–3E, event dispatch families F4E1/F899 and spawned type AF;
- object type58 and its descendants92–98/type20, including the queued VRAM transfer source-bank constructors;
- SCPU worker924D and the scroll-state fields used by active gameplay;
- third-demo types17/19 and type71 with its F28C/F0F8 queued-tile helper;
- fourth-demo typeBB, type1D/1E, typeBE and descriptor-selected palette task3;
- the type1D ROM-to-RAM block move, whose destination bank also requires migration;
- fourth-demo types21–25, their connected palette writes, fixed parent fields and child links;
- the independent palette-decay task, preserving its ROM descriptor reads.

The block-move omission was found by typed review even though the ordinary effective-address audit does not encode MVN/MVP accesses. The access checker now separately rejects any observed resident block move retaining original WRAM source/destination banks. A scan of163 existing audits found no other valid candidate move site of that category.

Both the SA-1 calls and the SCPU DMA queue producers must agree on the migrated banks. The forward DMA observer independently checks BW-RAM source bytes sent to VRAM and rejects original-WRAM sources. Reverse DMA and all HDMA effects are not independently covered by this callback.

RAM object fields and scratch pointers move to their migrated addresses; long code calls from SA-1 target the cloned banks. ROM descriptors stay ROM descriptors. Original SCPU-only math/MMIO behavior stays on SCPU; the cloned calls use the existing SA-1 math adapter.

The connected helper's stage≥10 WRAM branch is statically reviewed and relocated, but is outside the four unattended demo stages and does not gain a runtime-validation claim.

## Additional normal-input repair

An idle-boot followed by Start exposed a menu timeout write at00A158 still addressing old RAM1C00. The connected menu/input branches contain17 verified scalar references to1C00/1C02 and1E02/04/06/08; these are now migrated while ROM tables9216/921C remain unchanged.

The independent VRAM transfer observer then detected2,680 bytes of normal-start fill transfers sourced from original WRAM. C8FD constructed a bank7E queue descriptor while the producer wrote fill data into migrated402C00..402C43. Its verified16-bit bank literal now names40; DMA mode, offsets and fill data are unchanged. The final candidate passes normal start, pause/resume, death/respawn and delayed Start before its fresh full-rotation rerun.

## Continuation integrity

A separate validation-harness defect appeared after the third demo: bsnes Fast synchronization saved SA-1 PC0425 in the middle of LDA0200. Resuming decoded its operand02 as COP and entered the original8553 RTI vector. This was not repaired by changing ROM interrupt behavior. The supported Strict serialization mode restores a valid instruction-boundary snapshot. A 600+600 split versus uninterrupted1,200-frame causal check matches all1,147 completed-update records and final BWRAM, IRAM, framebuffer and serialized state exactly.

The final harness observes serialization itself, includes any additional update/script events in its final scene, records save-added cycles/audio, and rejects a save that crosses another video frame. Fresh final-chain evidence must use this one consistent probe.

## Evidence integrity

The release aggregator requires one ROM/probe/IPL/manifest lineage, exact saved-state ancestry, and uninterrupted input provenance. Per-video-frame counters must agree with every completed-update record, pending-mailbox balance, script-consume ordinal and save-added work. It requires the final wrapped snapshot still to be active gameplay, not a later frozen death state.

Each selector has an active same-layout SCPU-control comparison. Lifecycle exits additionally compare the complete 6→7→8 path through the exit update, script-consume sequence and exit metadata. This control isolates SA-1 execution from the relocated memory layout; it is not an untouched original-ROM equivalence claim. Observer-off controls must include boot and an active gameplay window and match the saved machine state, BW-RAM, IRAM, framebuffer and audio metrics exactly.

The final unit-test record binds the actual test log to all Python tools and source hashes, the original ROM and the final candidate ROM. Synthetic failures exercise mixed provenance, stale test records, invalid update positions, impossible save deltas, malformed script consumption, incomplete rotations and inactive observer coverage.

## Final validation

Final fresh-boot run: 45,600 video frames, one unchanged ROM and Strict probe, 76 consecutive own-state windows. Every window passes access, code-escape, mixed-helper ABI, OAM/CGRAM publication, observed forward VRAM DMA and progress checks. The final wrapped selection is active and unpaused, with 855 completed-update increments and 855 validated script consumptions.

| Selection | Internal stage | Entry frame | Exit frame | Consumed updates | Exit |
|---|---:|---:|---:|---:|---|
| 1 | 2 | 3,494 | 9,236 | 5,341 | Lifecycle; control matched |
| 2 | 6 | 13,076 | 20,406 | 7,087 | Script terminator |
| 3 | 4 | 24,244 | 28,805 | 4,320 | Script terminator |
| 0 | 0 | 32,642 | 40,662 | 7,619 | Lifecycle; control matched |
| 1, wrapped | 2 | 44,504 | Still active | 855 | Continuing |

Frames are zero-based from power-on. Internal stage indices are not asserted to be the game’s displayed stage numbers. Every completed selection traverses cleanup, ranking and logo before the next entry.

The same final ROM also passes:
- Standard controller chain: 2,820 video frames. Normal internal stage0 begins at frame763 of play780; pause holds the world timer for120 frames and resumes; death substates7→8→6 occur at offsets562,722,946 from the rush segment, followed by253 active updates.
- Delayed Start/title timeout/restart chain: 2,460 video frames, ending with317 active normal-stage gameplay frames and world timer316.
- Eleven SCPU-control windows,6,600 video frames in total. All compared logical-update fields and script-consume sequences match.
- Three observer-off windows,1,800 video frames. Serialized state, BW-RAM, IRAM, final framebuffer and audio sample/hash/energy metrics match observer-on exactly.

The first and fourth demos leave through lifecycle substates6→7→8 with one script tick remaining. The SCPU controls reproduce the same paths, exit metadata and common-update prefixes:837 and1,063 updates respectively. This is evidence of matching game lifecycle behavior, not an assumption that every visible death is a natural collision.

The final image is covered by98 guarded/control/observer cases totaling59,280 video frames. The menu/start-DMA changes also leave all45,600 unattended frames identical to the preceding candidate in608 artifact comparisons: RAM snapshots, framebuffer, per-update and per-frame records, and demo event logs. This cross-candidate check is separate from the original-ROM and same-layout controls.

## Speed and logical-update controls

Each active row is a600-video-frame window from the same quiescent state, with idle input. The control retains the same migrated memory layout and OAM implementation, and runs main dispatch on SCPU. Values isolate the contribution of SA-1 dispatch; they are not speed ratios against an untouched original ROM or whole-stage averages. Base video cadence is unchanged: the goal is less slowdown, not faster-than-normal game rules.

| Demo selector | Window ending at | SA-1 updates | SCPU updates | Increase | Common updates matched |
|---|---:|---:|---:|---:|---:|
| 1 | 6,600 | 600 | 588 | 2.04% | 588 |
| 2 | 19,800 | 599 | 485 | 23.51% | 485 |
| 3 | 27,000 | 600 | 600 | 0.00% | 600 |
| 3 | 28,200 | 600 | 582 | 3.09% | 582 |
| 0 | 37,200 | 600 | 594 | 1.01% | 594 |

The two longer lifecycle windows are not presented as gameplay speed measurements because they include ranking/logo work after exit. Compared fields are main, phase, substate, internal stage, world timer and object RAM FNV64 over0200..17FF, plus the script-consume sequence. They do not prove whole-machine equivalence.

## Reproduction

Use the matching owner-provided512KiB source, the pinned bsnes core78474e5d39f58872dc21aca18cf9eb583b147fe7 with the repository's existing research callbacks, and IPL SHA-256 c95f88b299030d5afa55b1031e2b5ef2dff650c4b4e6bb6f8b1359436521278f. Work from experiments/gradius3-sa1-rom. Do not use --plant-start. No fixture memory seeding is needed.

```sh
python3 tools/build_coldboot_resident.py --source "$SOURCE" \
  --output private/candidate51.sfc --report private/build.json
python3 tools/build_coldboot_resident_harness.py fix2
: > private/idle.input
previous=''
for n in $(seq 600 600 45600); do
  prefix="private/fix2c-idle-$n"
  state_args=(); startup_args=()
  if [ -n "$previous" ]; then state_args=(--state "$previous");
  else startup_args=(--allow-original-startup); fi
  python3 tools/run_coldboot_trial.py --probe private/coldboot-resident-probe \
    --rom private/candidate51.sfc --manifest source/coldboot-sa1.bml \
    --ipl "$IPL" --input private/idle.input --frames 600 \
    --output "$prefix" "${state_args[@]}" || exit
  python3 tools/check_coldboot_accesses.py "$prefix.audit.tsv" \
    "${startup_args[@]}" > "$prefix.access.json" || exit
  python3 tools/check_game_progress.py "$prefix.scenes.csv" \
    > "$prefix.progress.json" || exit
  previous="$prefix.state"
done
python3 tools/check_demo_rotation.py --rom private/candidate51.sfc \
  $(for n in $(seq 600 600 45600); do printf 'private/fix2c-idle-%s ' "$n"; done)
```

The loop uses Bash arrays. Build paths can be selected using SFC_BSNES_WORK, SFC_KERNEL_WORK and SFC_BOUNDARY_WORK as documented by the build tool. Each emulator run stays at one core, nice10,90seconds and2GiB; execute only one at a time. Strict snapshots are continuations from this same image, not old-version save states.

Normal input chain, fresh boot: boot600 uses coldboot-inputs-boot600.txt; play780 uses coldboot-inputs-stage2-select780.txt; pause240 uses normal-pause240.txt; rush600 uses coldboot-inputs-rush600.txt; respawn600 uses normal-idle.txt. Delayed-start chain, another fresh boot: boot600 uses normal-idle.txt; menu780 uses coldboot-inputs-stage2-select780.txt; play1080 uses normal-delayed-start1080.txt. Prefixes are fix2c-normal-* and fix2c-delayed-*. Each continuation takes only the preceding state from its own chain, and uses the same access/progress guards.

Build the same-layout control with tools/build_normal_scpu_control.py. The exact control windows and observer cases are in results/demo-rotation-fix-plan.json. Each first control window starts from the corresponding accelerated window's quiescent input state; later control windows continue the control's own output state. The final ROM itself never uses control seeding or host RAM edits. Rerun the listed observer cases with --observer-off and the identical ROM, controller and input state.

Use tools/run_release_tests.py with --source, --rom and --prefix private/fix2c-tests-final to bind the unit-test run. Rebuild the image independently and generate/apply the BPS with tools/bps_patch.py's create/apply functions; the recorded round trip uses source-copy ranges0→100000 and0→200000. Finally tools/summarize_demo_rotation.py requires --private private --rom private/candidate51.sfc --config results/demo-rotation-fix-plan.json --tag fix2c --frames 45600 and an --output path. The recorded probe hash identifies this build; a rebuilt platform-specific probe needs its own provenance/config and full rerun, not an edit to historical results.

## Limits

This is an independent implementation. Full-game/all-weapon/two-player/hardware certification is not claimed. Equal-prefix object checks are not whole-machine equivalence. Audio is monitored; acceleration can change event timing relative to video frames. ROM images, patches, private saves and raw emulator dumps are excluded from the repository.

Machine-readable evidence: `experiments/gradius3-sa1-rom/results/demo-rotation-fix-summary.json`, with the matching plan, negative reproductions, serialization causal check and menu noninterference summaries beside it. Several restored support/input files differ only by one terminal newline; their exact hashes are retained to reproduce this validation provenance.

**SFCメモリ拡張の横断研究（2026-10-25）**：[通常SRAM・SA-1 BW-RAM・Super FXとエミュレータ互換性](docs/SFC_MEMORY_EXPANSION.md)。仕様上限、実装実績、保存RAM保護、未検証事項を区別した資料。今回の追加ROM実行試験は未実施。

## 2026-10-18: Contra Spirits JP v0.2 expanded validation complete

The private playable is updated to a guarded 98-byte patch. Expanded testing found and fixed two live-HDMA picture regressions in Stage4 flight and Sarl scaling: those sequences use original ROM timing, with FastROM restored only after the native completed-scene exit. Final-hash tests include13 source/control/fast groups (17,160 video frames per variant), eight protected fight/ending scopes carried after exact final-ROM state/AV reruns, Mode7 A/B and2P representatives, Stage4→5, death/continue, HARD final battle/credits/FINAL SCORE and Start back to title. The natural2P heavy sample retains346→360 updates in360 frames;630 strict equal-work jobs take13.02% fewer elapsed clocks, not a whole-game speed claim. Two native-exit audio-phase variations are explicitly qualified with matching command order and masked-DMA proof; PCM/listening equivalence is not claimed. Later-route HP/checkpoint fixtures remain test-only, with no uninterrupted normal full-clear claim. [Exact scope, fixes and qualifications](experiments/contra-fastrom/expanded/EXPANDED-VALIDATION.md) / [release gate](experiments/contra-fastrom/expanded/results/release-summary.json). ROM delivery remains owner-private; this repository contains code, small patch data, input and numeric evidence only. The older Contra entry below is historical.

## 2026-10-17: Contra Spirits JP v0.1 private playable

The owner's exact Japanese revision-0 ROM is identified by SHA-256 and preserved. A guarded 44-byte FastROM patch retains original player/object/game logic and mirrors seven existing calls. In a natural two-player stage-1 vehicle-explosion replay (360 video frames), game updates improve from 346 to 360 and busy NMIs from 14 to 0. All 1,038 common logical jobs have matching input/output digests; their elapsed cost drops 13.03%. This is a representative sample, not a whole-game speed claim. One-player/cold-boot/opening/basic controls, a slow-speed same-layout control, observer-off full state and an independent 17-run replay pass. Later stages, every boss/handler, 2 PLAYERS B and hardware remain untested. Source, reproducible builder and numeric evidence: [experiments/contra-fastrom](experiments/contra-fastrom/TECHNICAL.md). The modified ROM is only in the owner's private Drive delivery, never this repository.

## 2026-10-17: Japanese Dracula v0.1 expanded validation complete

The ROM remains byte-identical to the early playable v0.1 (25 changed bytes). Representative late stages, Mode7 rotation, chandelier boarding/traversal, Slogra and stage4-head defeats, Gaibon entry, Dracula later phases/defeat/orb, ending through PRESENTED BY KONAMI, and death/continue were compared. Equal-output OAM work uses about 14% fewer clocks. Some unequal-work boss/ending windows show fewer busy NMIs, but random/timing divergence prevents a fixed-work FPS claim. Idle-time PRNG and audio-command onset differences are documented; no full uninterrupted playthrough, every boss, hardware, other emulators or complete listening equivalence is claimed. [Expanded report and exact limits](experiments/dracula-oam-fastrom/EXPANDED-VALIDATION.md). Existing Goemon results are unchanged. The earlier Dracula entry below is historical. ROM delivery remains owner-private; repository content is text/code/input/numeric evidence only.

## 2026-10-17: Japanese Akumajou Dracula early playable v0.1

A 25-byte OAM FastROM change preserves the Japanese game's content and ordinary start. Boot/name entry/stage 1-1 movement, jump, whip and pause/resume were checked. Limited 2,400-frame boot/title and 300-frame shared-state comparisons match the original video and OAM outputs. The targeted OAM routine uses about 14% fewer clocks in these samples; game update counts are unchanged, and heavy-scene slowdown reduction is not yet measured. This is an early playable release for iterative owner feedback, without a whole-game gate. [Changes and finite test scope](experiments/dracula-oam-fastrom/TECHNICAL.md). ROM delivery remains private; the repository contains builder, inputs and aggregate evidence only.

## 2026-10-17: Goemon Rev 2 FastROM v1.0

The unchanged v0.2 ROM is now designated v1.0 after completing the planned sampled checks and owner acceptance of the four audio clips and two normal-speed visual comparisons. See [release documentation](experiments/goemon-rev2/release-v1.0/README-ja.txt) and [current scope and gate status](results/2026-10-17/goemon-rev2/release-readiness/GATE_STATUS.md). Full continuous play, stage 7/8 boss clears, hardware and other emulators remain untested. Earlier progress notes below are historical; v1.0 changes packaging and documentation only, not ROM bytes.

## 2026-10-17: Goemon Rev 2 FastROM v0.2 validation in progress

Goemon v0.2 is the private playable candidate; v1.0 is not yet declared. The stage-six heavy-window result is 297→299 game updates in 300 frames (3→1 busy frames), not a whole-game speedup. See the [v0.2 implementation checkpoint](results/2026-10-17/goemon-rev2/V02_CHECKPOINT.md), [current release-readiness evidence](results/2026-10-17/goemon-rev2/release-readiness/RELEASE_READINESS.md), and [v1.0 acceptance gates](results/2026-10-17/goemon-rev2/release-readiness/RELEASE_GATE.md). Ordinary-input navigation now clears the final castle bosses and reaches the ending's 「おわり」 picture. The owner reported no issue after listening to the four presented comparison WAVs; this is limited to those clips. Normal-speed raster review remains open; see [gate status](results/2026-10-17/goemon-rev2/release-readiness/GATE_STATUS.md) for the exact sampled coverage and untested paths. Known raster differences are objectively localized; the first enemy-route divergence has been traced to the original timing-dependent PRNG, with later differences not treated as a same-event pass. ROM bytes are unchanged. The dated Chou/Gradius entries below are retained as history; the newest title-specific entry supersedes its older progress notes.

## 2026-10-17 JST: Chou Makai-Mura normal-play FastROM selected

FastROM v5 is the selected personal build (not SA-1). The second automatic demo retains 2,332 game updates while observed non-update frames fall from 25 to 3; the first demo already updates every frame. Normal start, movement/attack/jump, pause/unpause and death/revival were checked. Uninterrupted 14,400-frame final-ROM and 9,600-frame original/slow-control checks pass the documented comparisons. The investigated blank-transition transfer difference is masked before display enable. See the [final report](results/2026-10-16/chou-normal-play/FINAL_FASTROM_REPORT.md) for exact evidence and finite testing limits. ROM delivery is private; GitHub contains source and reports only. Earlier checkpoint text below is historical and superseded for this title.

## 2026-10-16 Chou Makai-Mura live-bridge checkpoint (not released)

The v4 slow-access control matches 9,600-frame video/audio and 3,344 logical game updates; a blank-transition DMA bank-byte difference remains under targeted review. Live OAM-only SA-1 transfer/worker tests are running: initial mean transfer-inclusive cost is higher than S-CPU, so isolated speedups are not treated as a playable performance result. Bounded FastROM v5 and normal-controller tests continue. See [working status](results/2026-10-16/chou-normal-play/WORKING_STATUS.md). No final ROM is released by this checkpoint.

# SFC Performance Lab

将来のSFC改造で選べる「計算をSA-1へ逃がす手段」と、その適用条件を調べる研究です。提供された6タイトルで、共通runtime、タイトル別profile、元CPUとの比較器、転送費用と割込み・保存RAMの検査を実装しました。

**現在の成果は、Gradius IIIの通常進行用SA-1版と、6タイトルを使った限定的な適用・拒否条件の実証です。** 全SFCの自動変換や、全場面の速度・追加機能を保証するものではありません。

## 2026-10-16 超魔界村の通常プレイ高速化（進行中）

本人の追加依頼で日本版原ROMを確認し、原処理を保持するFastROM候補と大きいSA-1 jobを比較中。14,400フレームの自動デモ試験では、2本目の2,332更新区間の更新抜けが25→4回。SA-1 culling＋OAMの隔離30入力も同値だが、転送・割込込みのlive移植とは別。通常操作と同配置対照の検証が継続中で、完成ROMは未配布。[測定と限界](results/2026-10-16/chou-normal-play/WORKING_STATUS.md)。以下の超魔界村に関する旧記述は過去時点の履歴。

## 2026-10-18 武器選択・1面から2面への移行修正（Fix3）

武器選択38操作・確定装備を原作と比較し、1面ボスを通常弾で倒した後の2面移行停止を修正。ボス経路は検証専用の被弾死抑止を明示して検証し、配布ROMには含めていません。SA-1高速化は維持。新規起動からの確認、全アドレス監査、デモ巡回回帰、191テストの範囲と限界は [Fix3記録](docs/GRADIUS3_MENU_TRANSITION_FIX_2026-10-18.md) を参照してください。ROM・BPSは所有者限定Driveのみです。

## 2026-10-16 デモ巡回の停止修正（Fix2）

Fix1の2種類目のデモ停止を再現し、敵・武器・メニュー・描画転送の移設漏れを修正。最終ROMで4種類のデモが一巡し、最初へ戻って855更新まで進む45,600フレームと通常操作回帰を確認した。各デモのSCPU対照、終了演出、観測器ON/OFF、144件のテストも合格。全編・実機保証とは区別する。[修正と検証範囲](docs/GRADIUS3_DEMO_ROTATION_FIX_2026-10-16.md)。以下は旧版の履歴。

## 2026-10-16 初回デモ後半の停止修正

先に提供した通常版で、初回デモ後半に画面とゲームが停止し、音だけが継続する不具合を同一ROMで再現した。間接分岐・オブジェクトRAM参照・ランキング遷移の移設漏れを修正した。検証結果と適用範囲は[停止修正報告](docs/GRADIUS3_DEMO_FREEZE_FIX_2026-10-16.md)を参照。以下の通常版報告は修正前の履歴。

## 2026-10-16 通常進行と最初のデモへの適用拡張

元の面順で開始する通常プレイ用SA-1版を実装。第6面だけだった本体処理の移管条件を、全ステージの通常プレイ状態と最初の自動デモへ広げた。無操作起動経路の不足も修正し、通常開始・ポーズ・死亡後の復帰を確認。全ステージでの動作保証や実機確認とは区別する。

[変更内容・測定結果・再現方法](docs/GRADIUS3_NORMAL_PLAY_2026-10-16.md)。以下は過去の版の記録。

## 2026-10-16 通常起動対応のSA-1試用版

起動時のRAM移行をROM側へ組み込み、通常の電源投入・メニュー操作から遊べる試用版を追加。通常面順版と植物面練習版を用意した。全体dispatchのSA-1移管は植物面の通常プレイ状態だけに限定し、他は元CPUで実行する。起動・入力・ポーズ・死亡後の再開・描画転送を有限試験し、全編保証はしない。

[実装・検証範囲・再現方法](docs/GRADIUS3_COLDBOOT_RESIDENT_2026-10-16.md)

## 2026-10-15 の追加試用版

本人が追加指定した第6面の触手場面に対し、既存OAM v0.1にステージ限定の当たり判定FastROM化を加えた試用版を作成し、本人専用Driveへ納品した。準備済みの触手3区間・各600 framesではゲーム更新回数が約2.8〜6.1%増えた。全編・全武器・ボス・実機の検証や、本人の試遊後の採用判断は未確認。旧OAM版と6タイトル基礎研究の完了は保持し、別タイトルや追加改修を自動開始しない。

[追加版の変更・再現・検証範囲](docs/GRADIUS3_STAGE6_COLLISION_2026-10-15.md) / [現在の扱い](docs/CURRENT_STATUS.md#2026-10-15-第6面の追加試用版)

## 目的から読む

- [現在地・完了条件・未対応](docs/CURRENT_STATUS.md) / [6タイトルの適用表](docs/SA1_APPLICABILITY_MATRIX.md)
- [ROM不要の検査・再現手順](docs/USAGE.md)
- [設計・コード・証拠の案内](docs/REPOSITORY_GUIDE.md)
- [次の開発を選ぶための課題](ROADMAP.md) / [研究経緯と固定版](docs/history/README.md)

## 実証した範囲

| 層 | 意味と到達点 |
| --- | --- |
| 隔離job | 自然なゲーム入力を別のSA-1試験へ渡し、計算結果・ABI・実アクセス・転送込み費用を比較。FF6 palette、RS1 scatter、魂斗羅の動的paletteなど |
| 公開契約の試験 | 未完成の出力をNMI/IRQなどのconsumerへ渡さない条件を検査。超魔界村の限定probeと、FF6の元CPU処理への有限遅延・故意の早期公開 |
| 実ゲームへのlive移植 | 毎回のゲーム入力で動作するGradius III OAM版。起動・操作・代表泡場面を確認。他の5作品は完成移植として提供していない |

この3層は別の証拠です。隔離計算と公開試験の両方が通っても、起動配置・save・consumerへの組込みが済んだことにはなりません。

## 数値の読み方

- Gradius III: 同一開始state・泡を維持する600 video framesで、ゲーム更新299→350（+17.1%）。同じSA-1配置のS-CPU OAM対照との比較で、全編一律の速度比ではありません。[条件と結果](docs/GRADIUS3_SA1_ROM_2026-10-11.md)
- FF6: 自然5組10入力の隔離jobで、受渡し込み約42.0–43.2%短縮。RS1: 自然4入力で21,774→20,370 clocks、約6.45%短縮。初回installは区間外で、ゲームFPSではありません。[FF6](docs/SA1_FF6_PUBLICATION_CONTRACT_2026-10-11.md) / [RS1](docs/SA1_SCATTER_JOB_ADAPTER_2026-10-11.md)
- 小さい仕事は逆効果にもなります。魂斗羅2-byte出力例は1,494→3,610 clocks。[費用と選別](docs/SA1_DYNAMIC_AND_PUBLICATION_CONTRACTS_2026-10-11.md)

HiROMは主要ROM窓8,388,608 addressの**記号的な配置比較**まで確認。ROM生成・起動・保存互換の成功とは分けています。[設計と残る条件](docs/SA1_HIROM_LAYOUT_FEASIBILITY_2026-10-11.md)

## まず検査する

repo root、Python 3標準libraryのみ。ROM・エミュレータ・追加downloadは不要です。

```sh
python3 scripts/check_repository.py
python3 -m unittest discover -s experiments/sa1-profile-runtime/tools -p 'test_*.py'
python3 -m unittest discover -s tools -p 'test_*.py'
```

これは案内・リンクとPythonの単体試験です。エミュレータ再実行や全ROM動作の検査ではありません。[その他の検査と私的入力](docs/USAGE.md)

## 入力・履歴・ライセンス

商用ROM、セーブ、state、raw trace、画面、実行binaryは収録しません。原本を保持し、公開するのは識別hash・再現code・独自解析・集計です。過去のmanifestは対応する固定commitで読み、現在のファイルhashに置き換えません。

Yamabuki由来の変更はGPL-3.0-only。[LICENSE](LICENSE)、[出典](metadata/README.md)、[独立性と既存資料の扱い](docs/INDEPENDENCE_AND_SCOPE.md)を参照してください。固定Yamabuki版への差分と、固定bsnesでの試験を保存する研究repoであり、エミュレータ本体の完全forkではありません。





